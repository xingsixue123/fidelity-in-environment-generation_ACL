`timescale 1ns/1ps
module tb;
  reg [3:0] A_in;
  reg [3:0] B_in;
  reg C_1;
  wire [3:0] S_ref;
  wire [3:0] S_dut;
  wire CO_ref;
  wire CO_dut;
    integer c,a,b;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({S_ref,CO_ref} !== {S_dut,CO_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
  TopModule dut (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));
  initial begin
    A_in = 4'd0;
    B_in = 4'd0;
    C_1 = 1'b0;
    for (c=0;c<2;c=c+1)
      for (a=0;a<16;a=a+1)
        for (b=0;b<16;b=b+1) begin
          C_1=c[0]; A_in=a[3:0]; B_in=b[3:0];
          #1 check;
        end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
