`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;          // posedges at 5,15,..  negedges at 10,20,..

  reg  rst_n;
  wire data_ref, data_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data_dut));

  // reference X/Z bits are wildcards, everything else must match exactly
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({255'b0, data_ref}, {255'b0, data_dut})) errors = errors + 1;
      #5;
    end
  end

  // One clock cycle of stimulus, entered right after a posedge (P).
  // Reset may be asserted (a_slot) and/or released (r_slot) at one of four
  // times inside the cycle: slot 0 = P+1, 1 = P+3, 2 = P+6, 3 = P+8 (-1 = none).
  task step(input integer a_slot, input integer r_slot);
    begin
      #1; if (a_slot == 0) rst_n = 1'b0; if (r_slot == 0) rst_n = 1'b1;
      #2; if (a_slot == 1) rst_n = 1'b0; if (r_slot == 1) rst_n = 1'b1;
      #3; if (a_slot == 2) rst_n = 1'b0; if (r_slot == 2) rst_n = 1'b1;
      #2; if (a_slot == 3) rst_n = 1'b0; if (r_slot == 3) rst_n = 1'b1;
      @(posedge clk);
    end
  endtask

  integer a_s, r_s, hold;
  // n cycles; with p>0 a reset event is started with probability 1/p per cycle
  task run(input integer n, input integer p);
    integer k;
    begin
      for (k = 0; k < n; k = k + 1) begin
        a_s = -1; r_s = -1;
        if (rst_n === 1'b1) begin
          if (p > 0 && ($urandom % p) == 0) begin
            a_s = $urandom % 4;
            if (a_s < 3 && ($urandom % 3) == 0) r_s = a_s + 1 + ($urandom % (3 - a_s));   // pulse inside one cycle
            else hold = $urandom % 4;
          end
        end else begin
          if (hold == 0) r_s = $urandom % 4; else hold = hold - 1;
        end
        step(a_s, r_s);
      end
    end
  endtask

  integer q;
  initial begin
    rst_n <= 1'b0;                 // reset from t=0
    hold = 1;
    @(posedge clk);                // t=5, still in reset
    run(3, 0);                     // released after 1..2 more edges
    run(60, 0);                    // 10 clean periods
    // reset at every slot while the sequence is at various phases
    for (q = 0; q < 24; q = q + 1) begin
      run(1 + (q % 7) + 6, 0);
      step(q % 4, -1);             // assert (pulse spanning edges) ...
      hold = q % 3;
      run(hold + 2, 0);            // ... and release later
    end
    run(60, 0);
    run(800, 12);
    run(800, 3);
    run(300, 25);
    run(60, 0);
    while (rst_n !== 1'b1) run(1, 0);
    run(30, 0);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
