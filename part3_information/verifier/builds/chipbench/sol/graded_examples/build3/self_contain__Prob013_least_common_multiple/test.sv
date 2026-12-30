`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg [7:0] A;
  reg [7:0] B;
  reg  vld_in;
  wire [15:0] ref_lcm_out, dut_lcm_out;
  wire [7:0] ref_mcd_out, dut_mcd_out;
  wire  ref_vld_out, dut_vld_out;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(ref_lcm_out), .mcd_out(ref_mcd_out), .vld_out(ref_vld_out));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(dut_lcm_out), .mcd_out(dut_mcd_out), .vld_out(dut_vld_out));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ((ref_vld_out !== dut_vld_out) || (ref_vld_out && ({ref_lcm_out,ref_mcd_out} !== {dut_lcm_out,dut_mcd_out}))) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial A=0;
  initial B=0;
  initial vld_in=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    for (integer scenario=0; scenario<7; scenario=scenario+1) begin
      @(negedge clk); vld_in=1;
      case (scenario)
        0: begin A=0; B=0; end
        1: begin A=0; B=9; end
        2: begin A=9; B=0; end
        3: begin A=12; B=18; end
        4: begin A=13; B=13; end
        5: begin A=7; B=15; end
        6: begin A=255; B=1; end
      endcase
      @(posedge clk); #2; check;
      @(negedge clk); vld_in=0;
      repeat (300) begin @(posedge clk); #2; check; end
    end
    repeat (800) begin
      @(negedge clk);
      A=$urandom;
      B=$urandom;
      vld_in=($urandom%4==0);
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst_n=0; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst_n=1; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
