`timescale 1ns/1ps
// Exhaustive testbench for the combinational full subtractor (8 input combinations),
// applied in several orders / with several settle times.
module tb;
  reg  A, B, Ci;
  wire D_ref, Co_ref, D_dut, Co_dut;

  RefModule u_ref (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
  TopModule u_dut (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

  integer errors  = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if ({D_dut, Co_dut} !== {D_ref, Co_ref}) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t A=%b B=%b Ci=%b ref(D,Co)=%b%b dut(D,Co)=%b%b",
                   $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
      end
    end
  endtask

  integer i, j, k;
  reg [31:0] seed = 32'h0BAD_CAFE;
  reg [31:0] rnd;

  initial begin
    A = 0; B = 0; Ci = 0;
    #2; check;
    // every vector, ascending then descending, compared twice
    for (i = 0; i < 8; i = i + 1) begin
      {A, B, Ci} = i[2:0];
      #1; check; #1; check;
    end
    for (i = 7; i >= 0; i = i - 1) begin
      {A, B, Ci} = i[2:0];
      #1; check; #1; check;
    end
    // every ordered pair of vectors (all transitions)
    for (i = 0; i < 8; i = i + 1)
      for (j = 0; j < 8; j = j + 1) begin
        {A, B, Ci} = i[2:0]; #1; check;
        {A, B, Ci} = j[2:0]; #1; check;
      end
    // single-input toggles
    for (i = 0; i < 8; i = i + 1) begin
      {A, B, Ci} = i[2:0]; #1; check;
      A = ~A;  #1; check;
      A = ~A;  #1; check;
      B = ~B;  #1; check;
      B = ~B;  #1; check;
      Ci = ~Ci; #1; check;
      Ci = ~Ci; #1; check;
    end
    // random order
    for (k = 0; k < 2000; k = k + 1) begin
      rnd = $random(seed);
      {A, B, Ci} = rnd[10:8];
      #(1 + rnd[1:0]); check;
    end
    #2;
    $finish;
  end

  initial begin
    #1_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
