`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst_n;
  reg [7:0] A;
  reg [7:0] B;
  reg  vld_in;
  wire [15:0] ref_lcm_out, dut_lcm_out;
  wire [7:0] ref_mcd_out, dut_mcd_out;
  wire  ref_vld_out, dut_vld_out;
  RefModule ref_u (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(ref_lcm_out), .mcd_out(ref_mcd_out), .vld_out(ref_vld_out));
  TopModule dut_u (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(dut_lcm_out), .mcd_out(dut_mcd_out), .vld_out(dut_vld_out));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_lcm_out !== dut_lcm_out) || (ref_mcd_out !== dut_mcd_out) || (ref_vld_out !== dut_vld_out)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial A=0;
  initial B=0;
  initial vld_in=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst_n=0;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst_n=1;
    for (i=0;i<1500;i=i+1) begin
      @(negedge clk);
      A=i%23+1;
      B=i%7+1;
      vld_in=(i%100==0);
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
