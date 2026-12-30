`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst;
  reg in_data;
  wire out_flag_ref;
  wire out_flag_dut;
  wire tb_match = ({out_flag_ref} === ({out_flag_ref} ^ {out_flag_dut} ^ {out_flag_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst(rst), .data(in_data), .flag(out_flag_ref));
  TopModule top_i (.clk(clk), .rst(rst), .data(in_data), .flag(out_flag_dut));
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
    rst = 0;
    randomize_inputs();
    repeat (3) step(0);
    rst = 1;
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
