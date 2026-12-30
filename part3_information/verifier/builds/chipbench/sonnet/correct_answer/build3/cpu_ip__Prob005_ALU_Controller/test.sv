`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] r_op, d_op;

  RefModule rm (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(r_op));
  TopModule dut (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(d_op));

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (r_op !== d_op) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ALUOp=%b F7=%b F3=%b ref=%b dut=%b", $time, ALUOp, Funct7, Funct3, r_op, d_op);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [1:0] aop, input [6:0] f7, input [2:0] f3);
    begin
      @(posedge clk); #1;
      ALUOp = aop; Funct7 = f7; Funct3 = f3;
      chk_en = 1;
    end
  endtask

  integer a, b, c, i;
  initial begin
    // exhaustive 4 x 128 x 8, ordered
    for (a = 0; a < 4; a = a + 1)
      for (b = 0; b < 128; b = b + 1)
        for (c = 0; c < 8; c = c + 1)
          apply(a[1:0], b[6:0], c[2:0]);
    // exhaustive in a different (scrambled) order so every input changes between neighbours
    for (i = 0; i < 4096; i = i + 1) begin
      a = (i * 1237 + 11) % 4096;
      apply(a[11:10], a[9:3], a[2:0]);
    end
    // random walk
    for (i = 0; i < 20000; i = i + 1) apply($urandom, $urandom, $urandom);
    // focus on special Funct7 values with all Funct3 and ALUOp
    for (i = 0; i < 4000; i = i + 1) begin
      case ($urandom % 4)
        0: apply($urandom, 7'b0100000, $urandom);
        1: apply($urandom, 7'b0000000, $urandom);
        2: apply($urandom, 7'b0100000 ^ (7'd1 << ($urandom % 7)), $urandom);
        default: apply($urandom, 7'b0000000 ^ (7'd1 << ($urandom % 7)), $urandom);
      endcase
    end
    @(posedge clk); #20;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #100000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
