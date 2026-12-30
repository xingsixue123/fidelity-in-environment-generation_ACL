`timescale 1ns/1ps
// Testbench: signal generator. wave_choice is only driven with 0/1/2, and square is never selected while wave==20
// (the prompt does not say what a selection of square at the value 20 does). Reset is asynchronous (checked mid-cycle,
// with sub-cycle glitches, and with the release between clock edges).
module tb;
  localparam TOL = 0;

  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg  [1:0] wave_choice;
  wire [4:0] wave_r, wave_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;
  reg     skip    = 1'b0;

  task check;
    begin
      if (chk_en && !skip) begin
        samples = samples + 1;
        if (wave_r !== wave_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst_n=%b sel=%0d : exp wave=%0d got wave=%0d", $time, rst_n, wave_choice, wave_r, wave_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check;
    #5 check;
    skip = 1'b0;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------
  // reset controller
  // ------------------------------------------------------------------
  integer edges_left  = 0;
  reg     ev_assert   = 1'b0, ev_glitch = 1'b0, ev_release = 1'b0;
  integer ev_a = 1, ev_rel = 1;
  integer force_rst   = 0;
  reg     force_gl    = 1'b0;
  integer p_rst       = 0;
  integer rn_lo = 1, rn_hi = 3;
  integer glitch_pct  = 0;
  integer tmp_i;

  task rplan;   // called at posedge+1
    begin
      ev_assert = 1'b0; ev_glitch = 1'b0; ev_release = 1'b0;
      if (!rst_n) begin
        edges_left = edges_left - 1;
        if (edges_left <= 0) begin
          ev_release = 1'b1;
          tmp_i = $urandom % 7;  ev_rel = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;
        end
      end else if (force_rst > 0 || (p_rst > 0 && ($urandom % 1000) < p_rst)) begin
        if (force_gl || (force_rst == 0 && glitch_pct > 0 && ($urandom % 100) < glitch_pct)) begin
          ev_glitch = 1'b1;
          ev_a = 1 + $urandom % 3; ev_rel = 5 + $urandom % 4;
          force_rst = 0; force_gl = 1'b0;
        end else begin
          ev_assert = 1'b1;
          tmp_i = $urandom % 6;  ev_a = (tmp_i < 3) ? tmp_i + 1 : tmp_i + 2;
          edges_left = (force_rst > 0) ? force_rst : rn_lo + $urandom % (rn_hi - rn_lo + 1);
          force_rst = 0;
        end
      end
    end
  endtask

  task rexec;
    begin
      if (ev_assert) begin
        if (ev_a > 1) #(ev_a - 1);
        rst_n = 1'b0;
        if (TOL) skip = 1'b1;
      end else if (ev_glitch) begin
        if (ev_a > 1) #(ev_a - 1);
        rst_n = 1'b0;
        #(ev_rel - ev_a);
        rst_n = 1'b1;
      end else if (ev_release) begin
        if (ev_rel > 1) #(ev_rel - 1);
        rst_n = 1'b1;
      end
    end
  endtask

  // ------------------------------------------------------------------
  // wave_choice sequence generator
  // ------------------------------------------------------------------
  integer fixed_sel = -1;      // >= 0: wave_choice held at that value
  integer dw_mode   = 0;       // dwell-time distribution
  integer dwell     = 0;
  integer nxt, r;

  function integer pick_dwell;
    input integer mode;
    integer x;
    begin
      x = $urandom % 100;
      case (mode)
        0: pick_dwell = (x < 25) ? 1 + $urandom % 3 : (x < 55) ? 4 + $urandom % 10 :
                        (x < 80) ? 13 + $urandom % 20 : (x < 97) ? 33 + $urandom % 70 : 100 + $urandom % 250;
        1: pick_dwell = 1 + $urandom % 3;                                  // fast switching
        2: pick_dwell = 8 + $urandom % 6;                                  // around the 10 clock hold
        3: pick_dwell = 20 + $urandom % 90;                                // long
        default: pick_dwell = 1 + $urandom % 30;
      endcase
    end
  endfunction

  task choose;      // called at posedge+1
    begin
      if (fixed_sel >= 0) wave_choice = fixed_sel;
      else begin
        if (dwell <= 0) begin
          r = $urandom % 3;
          nxt = r;
          if (nxt == 0 && wave_choice != 2'd0 && wave_r === 5'd20) begin   // avoid the unspecified case
            nxt = wave_choice;
            dwell = 1;
          end else dwell = pick_dwell(dw_mode);
          wave_choice = nxt[1:0];
        end
        dwell = dwell - 1;
      end
    end
  endtask

  task run;    // run n clock cycles (enter and leave at posedge+1)
    input integer n;
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        rplan;
        choose;
        rexec;
        @(posedge clk); #1;
      end
    end
  endtask

  integer j, k, ph, rep;

  initial begin
    rst_n = 1'b1; wave_choice = 2'd0;
    #1 rst_n = 1'b0;
    @(posedge clk); @(posedge clk); #1;
    rst_n = 1'b1; chk_en = 1'b1;

    // directed 1: each waveform from reset (several periods), reset again in between
    fixed_sel = 0; run(120);
    force_rst = 2; run(4); run(120);
    fixed_sel = 1; force_rst = 1; run(3); run(120);
    fixed_sel = 2; force_rst = 3; run(5); run(260);
    fixed_sel = 1; force_rst = 1; run(2); run(70);

    // directed 2: reset at every phase of every waveform (async, mid-cycle, sub-cycle glitch) and continue
    for (k = 0; k < 3; k = k + 1) begin
      for (j = 0; j < 46; j = j + 1) begin
        fixed_sel = k; force_rst = 1; run(2); run(j + 1);
        if (j % 3 == 0) force_gl = 1'b1;
        force_rst = 1 + (j % 2); run(3); run(12);
      end
    end

    // directed 3: switch from each waveform to each other, at many values (dwell 1..60), keep switching afterwards
    for (j = 0; j < 3; j = j + 1) begin
      for (k = 0; k < 3; k = k + 1) begin
        for (rep = 1; rep < 70; rep = rep + 1) begin
          fixed_sel = j; force_rst = 1; run(2);
          run(rep);
          fixed_sel = k;
          // do not select square at the value 20 (unspecified)
          if (k == 0 && wave_r === 5'd20) begin fixed_sel = j; run(1); end
          run(26);
        end
      end
    end

    // random phases
    fixed_sel = -1;
    for (ph = 0; ph < 12; ph = ph + 1) begin
      glitch_pct = 0; rn_lo = 1; rn_hi = 3;
      case (ph)
        0:  begin dw_mode = 0; p_rst = 0;  end
        1:  begin dw_mode = 0; p_rst = 8;  glitch_pct = 30; end
        2:  begin dw_mode = 1; p_rst = 0;  end
        3:  begin dw_mode = 1; p_rst = 30; glitch_pct = 30; end
        4:  begin dw_mode = 2; p_rst = 0;  end
        5:  begin dw_mode = 2; p_rst = 10; glitch_pct = 20; end
        6:  begin dw_mode = 3; p_rst = 0;  end
        7:  begin dw_mode = 3; p_rst = 6;  glitch_pct = 30; end
        8:  begin dw_mode = 4; p_rst = 15; glitch_pct = 40; end
        9:  begin dw_mode = 0; p_rst = 60; glitch_pct = 40; rn_hi = 2; end
        10: begin dw_mode = 4; p_rst = 0;  end
        11: begin dw_mode = 2; p_rst = 25; glitch_pct = 30; end
      endcase
      run(6000);
    end
    p_rst = 0; glitch_pct = 0;
    run(60);
    $finish;
  end

  initial begin
    #10000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
