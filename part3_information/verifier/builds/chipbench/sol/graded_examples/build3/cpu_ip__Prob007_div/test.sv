`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst;
  reg  signed_div_i;
  reg [31:0] opdata1_i;
  reg [31:0] opdata2_i;
  reg  start_i;
  reg  annul_i;
  wire [63:0] ref_result_o, dut_result_o;
  wire  ref_ready_o, dut_ready_o;
  RefModule ref_inst (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(ref_result_o), .ready_o(ref_ready_o));
  TopModule dut_inst (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(dut_result_o), .ready_o(dut_ready_o));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_result_o, ref_ready_o} !== {dut_result_o, dut_ready_o}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=1;
  initial signed_div_i=0;
  initial opdata1_i=0;
  initial opdata2_i=0;
  initial start_i=0;
  initial annul_i=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst=0;
    #1; check;
    for (integer scenario=0; scenario<5; scenario=scenario+1) begin
      @(negedge clk);
      start_i=1; annul_i=0;
      case (scenario)
        0: begin signed_div_i=0; opdata1_i=32'd100; opdata2_i=32'd7; end
        1: begin signed_div_i=1; opdata1_i=-32'd100; opdata2_i=32'd7; end
        2: begin signed_div_i=1; opdata1_i=-32'd100; opdata2_i=-32'd7; end
        3: begin signed_div_i=0; opdata1_i=32'h7fffffff; opdata2_i=32'd1; end
        4: begin signed_div_i=0; opdata1_i=32'd123; opdata2_i=0; end
      endcase
      repeat (39) begin @(posedge clk); #2; check; end
      @(negedge clk); start_i=0;
      @(posedge clk); #2; check;
    end
    @(negedge clk); start_i=1; annul_i=0; opdata1_i=32'd1234; opdata2_i=32'd13;
    repeat (8) begin @(posedge clk); #2; check; end
    @(negedge clk); annul_i=1;
    @(posedge clk); #2; check;
    @(negedge clk); start_i=0; annul_i=0;
    @(posedge clk); #2; check;
    repeat (800) begin
      @(negedge clk);
      signed_div_i=($urandom%4==0);
      opdata1_i=$urandom;
      opdata2_i=$urandom;
      start_i=($urandom%4==0);
      annul_i=($urandom%4==0);
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst=1; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst=0; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
