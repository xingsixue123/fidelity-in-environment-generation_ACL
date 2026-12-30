`timescale 1ns/1ps
module tb;
  reg A;
  reg B;
  reg Ci;
  wire D_ref;
  wire D_dut;
  wire Co_ref;
  wire Co_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({D_ref,Co_ref} !== {D_dut,Co_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
  TopModule dut (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));
  initial begin
    A = 1'b0;
    B = 1'b0;
    Ci = 1'b0;
    for (i=0;i<8;i=i+1) begin
      A=i[2]; B=i[1]; Ci=i[0];
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #50000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
