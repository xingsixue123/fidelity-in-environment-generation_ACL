`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg [7:0] A;
  reg [7:0] B;
  reg vld_in;
  wire [15:0] lcm_out_ref;
  wire [15:0] lcm_out_dut;
  wire [7:0] mcd_out_ref;
  wire [7:0] mcd_out_dut;
  wire vld_out_ref;
  wire vld_out_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [24:0] ref_vec = {lcm_out_ref, mcd_out_ref, vld_out_ref};
  wire [24:0] dut_vec = {lcm_out_dut, mcd_out_dut, vld_out_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    A = 0; B = 0; vld_in = 0;
    rst_n = 0; #22; rst_n = 1; checking = 1;
    @(negedge clk);
    for (i = 0; i < 12; i = i + 1) begin
      A = $urandom; B = $urandom;
      if (i == 0) begin A = 8'd0;  B = 8'd0;  end
      if (i == 1) begin A = 8'd0;  B = 8'd7;  end
      if (i == 2) begin A = 8'd7;  B = 8'd0;  end
      if (i == 3) begin A = 8'hff; B = 8'd1;  end
      if (i == 4) begin A = 8'hff; B = 8'hff; end
      if (i == 5) begin A = 8'd1;  B = 8'hff; end
      vld_in = 1;
      @(posedge clk);
      @(negedge clk); vld_in = 0;
      repeat (420) @(posedge clk);
    end
    checking = 0; $finish;
  end


  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
