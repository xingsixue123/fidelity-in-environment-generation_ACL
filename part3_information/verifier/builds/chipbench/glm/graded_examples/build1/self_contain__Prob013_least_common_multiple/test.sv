`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst_n;
  reg [7:0] in_A;
  reg [7:0] in_B;
  reg in_vld_in;
  wire [15:0] out_lcm_out_ref;
  wire [15:0] out_lcm_out_dut;
  wire [7:0] out_mcd_out_ref;
  wire [7:0] out_mcd_out_dut;
  wire out_vld_out_ref;
  wire out_vld_out_dut;
  wire tb_match = ({out_lcm_out_ref, out_mcd_out_ref, out_vld_out_ref} === ({out_lcm_out_ref, out_mcd_out_ref, out_vld_out_ref} ^ {out_lcm_out_dut, out_mcd_out_dut, out_vld_out_dut} ^ {out_lcm_out_ref, out_mcd_out_ref, out_vld_out_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(in_A), .B(in_B), .vld_in(in_vld_in), .lcm_out(out_lcm_out_ref), .mcd_out(out_mcd_out_ref), .vld_out(out_vld_out_ref));
  TopModule top_i (.clk(clk), .rst_n(rst_n), .A(in_A), .B(in_B), .vld_in(in_vld_in), .lcm_out(out_lcm_out_dut), .mcd_out(out_mcd_out_dut), .vld_out(out_vld_out_dut));
  task step(input integer unused);
    begin
      @(posedge clk);
      #1;
      clocks = clocks + 1;
      if (!tb_match) begin
        if (errors == 0) $display("First mismatch at %0t", $time);
        errors = errors + 1;
      end
    end
  endtask
  task randomize_inputs;
    begin
      in_A = $urandom;
      in_B = $urandom;
      in_vld_in = $urandom;
    end
  endtask
  initial begin
    rst_n = 0;
    randomize_inputs();
    repeat (3) step(0);
    rst_n = 1;
    for (i = 0; i < 300; i = i + 1) begin
      #6 randomize_inputs();
      step(0);
    end
    #1 $finish;
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
