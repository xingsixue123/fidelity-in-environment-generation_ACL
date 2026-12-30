`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg [3:0] in_A_in;
  reg [3:0] in_B_in;
  reg in_C_1;
  wire [3:0] out_S_ref;
  wire [3:0] out_S_dut;
  wire out_CO_ref;
  wire out_CO_dut;
  wire tb_match = ({out_S_ref, out_CO_ref} === ({out_S_ref, out_CO_ref} ^ {out_S_dut, out_CO_dut} ^ {out_S_ref, out_CO_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.A_in(in_A_in), .B_in(in_B_in), .C_1(in_C_1), .S(out_S_ref), .CO(out_CO_ref));
  TopModule top_i (.A_in(in_A_in), .B_in(in_B_in), .C_1(in_C_1), .S(out_S_dut), .CO(out_CO_dut));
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
      in_A_in = $urandom;
      in_B_in = $urandom;
      in_C_1 = $urandom;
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
