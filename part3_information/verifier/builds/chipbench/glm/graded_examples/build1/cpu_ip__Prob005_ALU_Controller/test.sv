`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg [1:0] in_ALUOp;
  reg [6:0] in_Funct7;
  reg [2:0] in_Funct3;
  wire [3:0] out_Operation_ref;
  wire [3:0] out_Operation_dut;
  wire tb_match = ({out_Operation_ref} === ({out_Operation_ref} ^ {out_Operation_dut} ^ {out_Operation_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.ALUOp(in_ALUOp), .Funct7(in_Funct7), .Funct3(in_Funct3), .Operation(out_Operation_ref));
  TopModule top_i (.ALUOp(in_ALUOp), .Funct7(in_Funct7), .Funct3(in_Funct3), .Operation(out_Operation_dut));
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
      in_ALUOp = $urandom;
      in_Funct7 = $urandom;
      in_Funct3 = $urandom;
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
