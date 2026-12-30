`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst_n;
  reg in_pass_request;
  wire [7:0] out_clock_ref;
  wire [7:0] out_clock_dut;
  wire out_red_ref;
  wire out_red_dut;
  wire out_yellow_ref;
  wire out_yellow_dut;
  wire out_green_ref;
  wire out_green_dut;
  wire tb_match = ({out_clock_ref, out_red_ref, out_yellow_ref, out_green_ref} === ({out_clock_ref, out_red_ref, out_yellow_ref, out_green_ref} ^ {out_clock_dut, out_red_dut, out_yellow_dut, out_green_dut} ^ {out_clock_ref, out_red_ref, out_yellow_ref, out_green_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst_n(rst_n), .pass_request(in_pass_request), .clock(out_clock_ref), .red(out_red_ref), .yellow(out_yellow_ref), .green(out_green_ref));
  TopModule top_i (.clk(clk), .rst_n(rst_n), .pass_request(in_pass_request), .clock(out_clock_dut), .red(out_red_dut), .yellow(out_yellow_dut), .green(out_green_dut));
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
      in_pass_request = $urandom;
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
