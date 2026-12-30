`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst_n;
  reg in_valid_a;
  reg in_data_a;
  wire out_ready_a_ref;
  wire out_ready_a_dut;
  wire out_valid_b_ref;
  wire out_valid_b_dut;
  wire [5:0] out_data_b_ref;
  wire [5:0] out_data_b_dut;
  wire tb_match = ({out_ready_a_ref, out_valid_b_ref, out_data_b_ref} === ({out_ready_a_ref, out_valid_b_ref, out_data_b_ref} ^ {out_ready_a_dut, out_valid_b_dut, out_data_b_dut} ^ {out_ready_a_ref, out_valid_b_ref, out_data_b_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_a(in_valid_a), .data_a(in_data_a), .ready_a(out_ready_a_ref), .valid_b(out_valid_b_ref), .data_b(out_data_b_ref));
  TopModule top_i (.clk(clk), .rst_n(rst_n), .valid_a(in_valid_a), .data_a(in_data_a), .ready_a(out_ready_a_dut), .valid_b(out_valid_b_dut), .data_b(out_data_b_dut));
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
      in_valid_a = $urandom;
      in_data_a = $urandom;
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
