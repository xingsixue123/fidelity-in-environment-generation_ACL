`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg [7:0] in_A;
  wire [15:0] out_B_ref;
  wire [15:0] out_B_dut;
  wire tb_match = ({out_B_ref} === ({out_B_ref} ^ {out_B_dut} ^ {out_B_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.A(in_A), .B(out_B_ref));
  TopModule top_i (.A(in_A), .B(out_B_dut));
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
