`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  initial forever #5 clk_in = ~clk_in;    // posedges at 5,15,..  negedges at 10,20,..

  reg  rst;
  wire o_ref, o_dut;

  RefModule ref_i (.clk_in(clk_in), .rst(rst), .clk_out(o_ref));
  TopModule dut_i (.clk_in(clk_in), .rst(rst), .clk_out(o_dut));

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
      if (!eqx({255'b0, o_ref}, {255'b0, o_dut})) errors = errors + 1;
      #5;
    end
  end

  // One clock cycle of stimulus, entered right after a posedge (P).
  // Reset may be asserted (a_slot) and/or released (r_slot) at one of four
  // times inside the cycle: slot 0 = P+1, 1 = P+3, 2 = P+6, 3 = P+8 (-1 = none).
  task step(input integer a_slot, input integer r_slot);
    begin
      #1; if (a_slot == 0) rst = 1'b0; if (r_slot == 0) rst = 1'b1;
      #2; if (a_slot == 1) rst = 1'b0; if (r_slot == 1) rst = 1'b1;
      #3; if (a_slot == 2) rst = 1'b0; if (r_slot == 2) rst = 1'b1;
      #2; if (a_slot == 3) rst = 1'b0; if (r_slot == 3) rst = 1'b1;
      @(posedge clk_in);
    end
  endtask

  integer a_s, r_s, hold;
  // n cycles; with p>0 a reset event is started with probability 1/p per cycle
  task run(input integer n, input integer p);
    integer k;
    begin
      for (k = 0; k < n; k = k + 1) begin
        a_s = -1; r_s = -1;
        if (rst === 1'b1) begin
          if (p > 0 && ($urandom % p) == 0) begin
            a_s = $urandom % 4;
            if (a_s < 3 && ($urandom % 3) == 0) r_s = a_s + 1 + ($urandom % (3 - a_s));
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
    rst <= 1'b0;                   // reset from t=0
    hold = 1;
    @(posedge clk_in);             // t=5, still in reset
    run(2, 0);                     // release some cycles later (between edges)
    run(87 * 7 + 5, 0);            // 7 full super periods (87 cycles each)
    // mid-run reset in the middle: asserted between edges, held 2 edges
    step(2, -1); step(-1, -1); step(-1, -1);
    step(-1, 1);                   // release between edges
    run(87 * 7 + 11, 0);           // 7 more full super periods
    // reset asserted at various points of the 87-cycle super period
    for (q = 0; q < 12; q = q + 1) begin
      run(5 + q * 8 + (q % 3), 0);
      step(q % 4, -1);
      hold = q % 3;
      run(hold + 2, 0);
    end
    run(87 * 3, 0);
    run(2000, 70);
    run(600, 12);
    run(87 * 3 + 20, 0);
    while (rst !== 1'b1) run(1, 0);
    run(30, 0);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
