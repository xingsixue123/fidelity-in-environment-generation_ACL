`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst_n;
  reg in_data;
  wire out_match_ref;
  wire out_match_dut;
  wire out_not_match_ref;
  wire out_not_match_dut;
  wire tb_match = ({out_match_ref, out_not_match_ref} === ({out_match_ref, out_not_match_ref} ^ {out_match_dut, out_not_match_dut} ^ {out_match_ref, out_not_match_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(in_data), .match(out_match_ref), .not_match(out_not_match_ref));
  TopModule top_i (.clk(clk), .rst_n(rst_n), .data(in_data), .match(out_match_dut), .not_match(out_not_match_dut));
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
      in_data = $urandom;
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
