`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst_n;
  reg in_set;
  reg [3:0] in_set_num;
  wire [3:0] out_number_ref;
  wire [3:0] out_number_dut;
  wire out_zero_ref;
  wire out_zero_dut;
  wire tb_match = ({out_number_ref, out_zero_ref} === ({out_number_ref, out_zero_ref} ^ {out_number_dut, out_zero_dut} ^ {out_number_ref, out_zero_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(in_set), .set_num(in_set_num), .number(out_number_ref), .zero(out_zero_ref));
  TopModule top_i (.clk(clk), .rst_n(rst_n), .set(in_set), .set_num(in_set_num), .number(out_number_dut), .zero(out_zero_dut));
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
      in_set = $urandom;
      in_set_num = $urandom;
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
