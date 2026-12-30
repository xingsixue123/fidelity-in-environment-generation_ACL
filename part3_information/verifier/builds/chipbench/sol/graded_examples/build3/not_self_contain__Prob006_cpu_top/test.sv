`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  inputReady;
  reg  reset_n;
  reg  clk;
  wire  ref_readM, dut_readM;
  wire [15:0] ref_address, dut_address;
  wire [15:0] ref_num_inst, dut_num_inst;
  wire [15:0] ref_output_port, dut_output_port;
  tri [15:0] ref_data, dut_data;
  function automatic [15:0] instruction(input [15:0] addr);
  case (addr)
    0: instruction=16'h4005; // ADI R0,R0,5
    1: instruction=16'h4103; // ADI R1,R0,3
    2: instruction=16'h5201; // ORI R2,R0,1
    3: instruction=16'hf6c0; // ADD R3,R1,R2
    4: instruction=16'hfc1c; // WWD R3
    default: instruction=16'hf01d; // HLT
  endcase
endfunction
wire [15:0] ref_mem_data=instruction(ref_address);
wire [15:0] dut_mem_data=instruction(dut_address);
  assign ref_data = ref_readM ? ref_mem_data : 16'hzzzz;
  assign dut_data = dut_readM ? dut_mem_data : 16'hzzzz;
  RefModule ref_inst (.readM(ref_readM), .address(ref_address), .data(ref_data), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(ref_num_inst), .output_port(ref_output_port));
  TopModule dut_inst (.readM(dut_readM), .address(dut_address), .data(dut_data), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(dut_num_inst), .output_port(dut_output_port));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_readM, ref_address, ref_num_inst, ref_output_port, ref_data} !== {dut_readM, dut_address, dut_num_inst, dut_output_port, dut_data}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial inputReady=0;
  initial reset_n=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    reset_n=1;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      inputReady=($urandom%4==0);
      
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); reset_n=0; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); reset_n=1; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
