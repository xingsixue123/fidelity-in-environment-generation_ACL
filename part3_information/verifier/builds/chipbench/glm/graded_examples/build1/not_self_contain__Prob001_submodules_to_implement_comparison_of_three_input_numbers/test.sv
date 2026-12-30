`timescale 1ns/1ns
module slave_mod (
    input clk,
    input rst_n,
    input [7:0] a,
    input [7:0] b,
    output reg [7:0] c_out
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) c_out <= 8'd0;
        else c_out <= (a < b) ? a : b;
    end
endmodule
`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst_n;
  reg [7:0] in_a;
  reg [7:0] in_b;
  reg [7:0] in_c;
  wire [7:0] out_d_ref;
  wire [7:0] out_d_dut;
  wire tb_match = ({out_d_ref} === ({out_d_ref} ^ {out_d_dut} ^ {out_d_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(in_a), .b(in_b), .c(in_c), .d(out_d_ref));
  TopModule top_i (.clk(clk), .rst_n(rst_n), .a(in_a), .b(in_b), .c(in_c), .d(out_d_dut));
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
      in_a = $urandom;
      in_b = $urandom;
      in_c = $urandom;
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
