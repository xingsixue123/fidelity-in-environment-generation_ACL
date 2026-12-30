`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, vld_in;
  reg [7:0] A, B;
  wire [15:0] ref_lcm, dut_lcm;
  wire [7:0] ref_mcd, dut_mcd;
  wire ref_vld, dut_vld;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i, guard;
  reg [15:0] va, vb;

  RefModule r(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
              .lcm_out(ref_lcm), .mcd_out(ref_mcd), .vld_out(ref_vld));
  TopModule d(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
              .lcm_out(dut_lcm), .mcd_out(dut_mcd), .vld_out(dut_vld));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ref_vld, ref_lcm, ref_mcd} !== {dut_vld, dut_lcm, dut_mcd}) begin
          if (errors < 10) $display("MISMATCH at %0t: A=%0d B=%0d ref=%b/%0d/%0d dut=%b/%0d/%0d",
            $time, A, B, ref_vld, ref_lcm, ref_mcd, dut_vld, dut_lcm, dut_mcd);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; vld_in = 0; A = 0; B = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 24; i = i + 1) begin
      if (i == 0) begin va = 8'd12; vb = 8'd18; end
      else if (i == 1) begin va = 8'd0; vb = 8'd7; end
      else if (i == 2) begin va = 8'd0; vb = 8'd0; end
      else if (i == 3) begin va = 8'd255; vb = 8'd255; end
      else if (i == 4) begin va = 8'd1; vb = 8'd255; end
      else begin va = $urandom; vb = $urandom; end
      @(posedge clk); A <= va[7:0]; B <= vb[7:0]; vld_in <= 1;
      @(posedge clk); vld_in <= 0;
      guard = 0;
      while (!ref_vld && guard < 1000) begin
        @(posedge clk); #2; guard = guard + 1;
      end
      repeat (3) @(posedge clk);
    end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
