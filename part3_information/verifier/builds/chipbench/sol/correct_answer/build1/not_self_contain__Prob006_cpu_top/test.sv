`timescale 1ns/1ps
module tb;
  reg clk=0, reset_n=0, inputReady=0;
  always #5 clk=~clk;
  wire ref_readM, dut_readM;
  wire [15:0] ref_address, dut_address, ref_num_inst, dut_num_inst;
  wire [15:0] ref_output_port, dut_output_port;
  tri [15:0] ref_data, dut_data;
  reg [15:0] ref_mem [0:255], dut_mem [0:255];
  assign ref_data = (reset_n && ref_readM) ? ref_mem[ref_address[7:0]] : 16'bz;
  assign dut_data = (reset_n && dut_readM) ? dut_mem[dut_address[7:0]] : 16'bz;
  RefModule ref_u(.readM(ref_readM),.address(ref_address),.data(ref_data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(ref_num_inst),.output_port(ref_output_port));
  TopModule dut_u(.readM(dut_readM),.address(dut_address),.data(dut_data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(dut_num_inst),.output_port(dut_output_port));
  integer errors=0, samples=0, i;
  reg testing=0;
  task check;
    begin
      samples=samples+1;
      if ({ref_readM,ref_address,ref_num_inst,ref_output_port,ref_data} !==
          {dut_readM,dut_address,dut_num_inst,dut_output_port,dut_data}) begin
        errors=errors+1;
        if(errors<8) $display("Mismatch at %0t ref pc=%h n=%d out=%h data=%h dut pc=%h n=%d out=%h data=%h",$time,ref_address,ref_num_inst,ref_output_port,ref_data,dut_address,dut_num_inst,dut_output_port,dut_data);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  always @(posedge clk) begin
    if (reset_n && inputReady && !ref_readM && ref_address>=16'h40 && ref_address<16'h100 && ref_data!==16'bz)
      ref_mem[ref_address[7:0]] <= ref_data;
    if (reset_n && inputReady && !dut_readM && dut_address>=16'h40 && dut_address<16'h100 && dut_data!==16'bz)
      dut_mem[dut_address[7:0]] <= dut_data;
    #1; if(testing)check;
  end
  initial begin
    for(i=0;i<256;i=i+1) begin ref_mem[i]=16'hf01d; dut_mem[i]=16'hf01d; end
    // ADI, ADD, WWD, SWD, LWD, BEQ, ORI and HLT.
    ref_mem[0]=16'h4105; ref_mem[1]=16'h4203; ref_mem[2]=16'hf6c0;
    ref_mem[3]=16'hfc1c; ref_mem[4]=16'h8340; ref_mem[5]=16'h7140;
    ref_mem[6]=16'hf41c; ref_mem[7]=16'h1702; ref_mem[8]=16'h4000;
    ref_mem[9]=16'h5601; ref_mem[10]=16'hf81c; ref_mem[11]=16'hf01d;
    for(i=0;i<12;i=i+1) dut_mem[i]=ref_mem[i];
    ref_mem[64]=0; dut_mem[64]=0;
    repeat(3) @(negedge clk); testing=1; reset_n=1;
    for(i=0;i<180;i=i+1) begin
      @(negedge clk); inputReady=(i%7!=0); if(i==120)reset_n=0; if(i==123)reset_n=1; #1; check;
    end
    completed=1;
    $finish;
  end
endmodule
