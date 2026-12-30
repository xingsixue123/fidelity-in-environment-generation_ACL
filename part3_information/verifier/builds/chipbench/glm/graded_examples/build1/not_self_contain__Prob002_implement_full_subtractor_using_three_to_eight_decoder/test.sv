`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg in_A;
  reg in_B;
  reg in_Ci;
  wire out_D_ref;
  wire out_D_dut;
  wire out_Co_ref;
  wire out_Co_dut;
  wire tb_match = ({out_D_ref, out_Co_ref} === ({out_D_ref, out_Co_ref} ^ {out_D_dut, out_Co_dut} ^ {out_D_ref, out_Co_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.A(in_A), .B(in_B), .Ci(in_Ci), .D(out_D_ref), .Co(out_Co_ref));
  TopModule top_i (.A(in_A), .B(in_B), .Ci(in_Ci), .D(out_D_dut), .Co(out_Co_dut));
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
      in_Ci = $urandom;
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
