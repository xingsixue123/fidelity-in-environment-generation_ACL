`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg [7:0] in_in_A;
  reg [7:0] in_in_B;
  reg [1:0] in_in_operation;
  wire [7:0] out_out_c_ref;
  wire [7:0] out_out_c_dut;
  wire tb_match = ({out_out_c_ref} === ({out_out_c_ref} ^ {out_out_c_dut} ^ {out_out_c_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.in_A(in_in_A), .in_B(in_in_B), .in_operation(in_in_operation), .out_c(out_out_c_ref));
  TopModule top_i (.in_A(in_in_A), .in_B(in_in_B), .in_operation(in_in_operation), .out_c(out_out_c_dut));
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
      in_in_A = $urandom;
      in_in_B = $urandom;
      in_in_operation = $urandom;
    end
  endtask
  initial begin
    randomize_inputs();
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
