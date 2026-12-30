`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n, mode;
  wire zero_ref, zero_dut;
  wire [3:0] num_ref, num_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_ref), .zero(zero_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_dut), .zero(zero_dut));

  // reference X (and only reference X) is "don't care" per bit
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({251'b0, zero_ref, num_ref}, {251'b0, zero_dut, num_dut})) errors = errors + 1;
      #5;
    end
  end

  // wait n rising edges, land 2 ns after the last one
  task automatic edges(input integer n);
    begin
      repeat (n) @(posedge clk);
      #2;
    end
  endtask

  // Called at posedge+2.  Assert reset a ns after the latest posedge, hold it w ns, release,
  // then resynchronise to posedge+2 of the first edge after the release (a+w must not hit an edge / sample instant).
  task automatic rst_ev(input real a, input real w);
    begin
      #(a - 2.0);
      rst_n = 1'b0;
      #(w);
      rst_n = 1'b1;
      @(posedge clk);
      #2;
    end
  endtask

  integer i, ph, k, run;
  real ra, rw;
  initial begin
    rst_n <= 1'b0;  mode <= 1'b1;                      // asynchronous reset from t = 0
    @(posedge clk); #2;
    edges(2);                                          // reset low over 3 rising edges
    rst_n = 1'b1;
    edges(35);                                         // counting up through several wraps 9 -> 0
    mode = 1'b0; edges(35);                            // counting down through several wraps 0 -> 9
    mode = 1'b1; edges(3);
    mode = 1'b0; edges(3);
    mode = 1'b1; edges(1);
    mode = 1'b0; edges(1);
    for (i = 0; i < 24; i = i + 1) begin mode = i[0]; edges(1); end   // toggling every cycle
    for (i = 0; i < 24; i = i + 1) begin mode = ~i[0]; edges(1); end

    // directed resets in various states, mode held at 0 / 1 across the reset release
    mode = 1'b1; rst_ev(2.0, 12.5);                    // first edge after release counting up
    edges(4);
    mode = 1'b0; rst_ev(2.0, 12.5);                    // first edge after release counting down (0 -> 9)
    edges(4);
    mode = 1'b0; rst_ev(7.5, 11.0);
    edges(2);
    mode = 1'b1; rst_ev(2.0, 22.5);
    edges(9);                                          // up to 9 + reset at the wrap
    rst_ev(3.0, 0.8);                                  // glitch between edges, no clock edge inside
    edges(10);
    rst_ev(6.0, 2.5);
    edges(3);
    mode = 1'b0;
    rst_ev(2.0, 1.0);
    edges(12);

    // random traffic: mode held for random runs, plus per-cycle random mode; random resets
    for (ph = 0; ph < 4; ph = ph + 1) begin
      run = 0;
      for (i = 0; i < 1000; i = i + 1) begin
        case (ph)
          0: mode = $urandom;                                  // random every cycle
          1: begin if (run <= 0) begin mode = $urandom; run = $urandom_range(1, 25); end run = run - 1; end   // long runs
          2: begin if (run <= 0) begin mode = ~mode;    run = $urandom_range(1, 4);  end run = run - 1; end   // short alternating runs
          default: begin if (run <= 0) begin mode = ($urandom_range(0, 3) != 0); run = $urandom_range(1, 12); end run = run - 1; end
        endcase
        if ($urandom_range(0, 59) == 0) begin
          k = $urandom_range(0, 5);
          case (k)
            0: begin ra = 2.0; rw = 1.0;  end
            1: begin ra = 2.0; rw = 12.5; end
            2: begin ra = 3.0; rw = 21.5; end
            3: begin ra = 6.0; rw = 2.5;  end
            4: begin ra = 7.5; rw = 11.0; end
            default: begin ra = 2.0; rw = 26.5; end
          endcase
          rst_ev(ra, rw);
        end else
          edges(1);
      end
    end
    edges(5);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
