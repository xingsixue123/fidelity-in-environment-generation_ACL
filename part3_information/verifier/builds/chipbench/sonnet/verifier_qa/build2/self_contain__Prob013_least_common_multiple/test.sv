`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;          // posedges at 5,15,..  negedges at 10,20,..

  reg         rst_n, vld_in;
  reg  [7:0]  A, B;
  wire [15:0] lcm_r, lcm_d;
  wire [7:0]  mcd_r, mcd_d;
  wire        vld_r, vld_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_r), .mcd_out(mcd_r), .vld_out(vld_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_d), .mcd_out(mcd_d), .vld_out(vld_d));

  // reference X/Z bits are wildcards, everything else must match exactly
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  reg [255:0] rv, dv;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...).
  // vld_out always; lcm_out / mcd_out only while the reference's vld_out is 1.
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      rv = {232'b0, vld_r, (vld_r === 1'b1) ? {lcm_r, mcd_r} : {24{1'bx}}};
      dv = {232'b0, vld_d, lcm_d, mcd_d};
      if (!eqx(rv, dv)) errors = errors + 1;
      #5;
    end
  end

  // number of subtraction edges needed by the reference algorithm
  function integer nsub(input integer x0, input integer y0);
    integer x, y, c;
    begin
      x = x0; y = y0; c = 0;
      while (x != y) begin
        if (x > y) x = x - y; else y = y - x;
        c = c + 1;
      end
      nsub = c;
    end
  endfunction

  // one cycle of stimulus; entered right after a posedge (P), inputs applied at P+2
  task cyc(input v, input [7:0] a, input [7:0] b);
    begin
      vld_in = v; A = a; B = b;
      @(posedge clk); #2;
    end
  endtask

  function [7:0] rnd8(input integer dummy);       // random operand incl. zero / 255 / 1 corners
    integer r;
    begin
      r = $urandom % 12;
      case (r)
        0: rnd8 = 8'd0;
        1: rnd8 = 8'd255;
        2: rnd8 = 8'd1;
        default: rnd8 = $urandom;
      endcase
    end
  endfunction

  task idle(input integer n);                     // vld_in low, A/B wander
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) cyc(1'b0, $urandom, $urandom);
    end
  endtask

  // Request: edge L (the next edge) accepts the pair (the machine must be idle for sure).
  //  hold  : vld_in stays 1 for 'hold' consecutive edges (extra ones are ignored: machine busy)
  //  noise : 0 none, 1 sparse, 2 dense, 3 continuous vld_in with random operands while busy (edges L+1..L+k only)
  //  gap   : extra idle edges after the Finish window
  // Afterwards the next request is at edge L+k+5+gap (vld_out has pulsed and >=2 further idle cycles passed).
  task request(input [7:0] a, input [7:0] b, input integer hold, input integer noise, input integer gap);
    integer k, e, v, h;
    begin
      k = nsub(a, b);
      h = hold;
      if (h - 1 > k) h = k + 1;                   // never reach the Finish handshake
      cyc(1'b1, a, b);                            // edge L
      for (e = 1; e <= k + 4 + gap; e = e + 1) begin
        v = 0;
        if (e < h) v = 1;
        else if (e <= k) begin
          case (noise)
            1: v = (($urandom % 4) == 0);
            2: v = (($urandom % 8) != 0);
            3: v = 1;
            default: v = 0;
          endcase
        end
        if (v) cyc(1'b1, rnd8(0), rnd8(0)); else cyc(1'b0, $urandom, $urandom);
      end
    end
  endtask

  // the 255/1 scenario: accepted pair needs 254 subtractions, a mix of requests (also with
  // a zero operand) arrives while it is running and must be ignored
  task big_busy;
    integer e;
    begin
      cyc(1'b1, 8'd255, 8'd1);                    // edge L
      cyc(1'b1, 8'd3, 8'd5);                      // L+1 (busy)
      cyc(1'b0, $urandom, $urandom);
      cyc(1'b1, 8'd0, 8'd7);                      // zero operand while busy
      cyc(1'b1, 8'd9, 8'd0);
      cyc(1'b1, 8'd0, 8'd0);
      for (e = 6; e <= 245; e = e + 1) begin
        if (e < 40)              begin if ($urandom % 3 == 0) cyc(1'b1, rnd8(0), rnd8(0)); else cyc(1'b0, $urandom, $urandom); end
        else if (e < 100)        cyc(1'b1, rnd8(0), rnd8(0));                       // vld_in held high
        else if (e < 180)        begin if ($urandom % 8 != 0) cyc(1'b1, rnd8(0), rnd8(0)); else cyc(1'b0, $urandom, $urandom); end
        else                     begin if ($urandom % 4 == 0) cyc(1'b1, rnd8(0), rnd8(0)); else cyc(1'b0, $urandom, $urandom); end
      end
      idle(300);                                  // finish, single pulse, then quiet
    end
  endtask

  // reset helpers: entered at P+2
  task rst_pulse_edges(input integer nedges);     // asserted now, released at P'+2 after nedges edges
    begin
      rst_n = 1'b0;
      repeat (nedges) begin @(posedge clk); #2; end
      rst_n = 1'b1;
    end
  endtask

  integer i, j, g, ha, kk;
  reg [7:0] pa, pb, gg, xx, yy;
  initial begin
    rst_n <= 1'b0; vld_in <= 1'b0; A <= 8'd0; B <= 8'd0;     // reset from t=0
    @(posedge clk); #2;                                      // t=7
    idle(1);
    rst_n = 1'b1;                                            // released at t=17 (after the 2nd posedge)
    idle(3);

    // ---- directed pairs, quiet and busy-noise variants ----
    request(8'd12, 8'd18, 1, 0, 0);
    request(8'd18, 8'd12, 1, 0, 0);
    request(8'd7,  8'd7,  1, 0, 0);
    request(8'd1,  8'd1,  1, 0, 1);
    request(8'd255, 8'd255, 1, 0, 0);
    request(8'd13, 8'd17, 1, 0, 0);
    request(8'd17, 8'd13, 3, 0, 2);
    request(8'd1,  8'd5,  2, 0, 0);
    request(8'd5,  8'd1,  4, 0, 0);
    request(8'd100, 8'd10, 1, 1, 0);
    request(8'd10, 8'd100, 3, 1, 0);
    request(8'd48, 8'd36, 2, 2, 0);
    request(8'd64, 8'd128, 1, 2, 3);
    request(8'd128, 8'd64, 1, 0, 0);
    request(8'd200, 8'd150, 5, 3, 0);
    request(8'd97, 8'd89, 1, 2, 0);
    request(8'd255, 8'd85, 1, 1, 0);
    request(8'd170, 8'd255, 6, 3, 1);
    request(8'd250, 8'd255, 1, 0, 0);
    request(8'd2, 8'd3, 1, 0, 0);
    request(8'd3, 8'd2, 1, 0, 0);
    request(8'd2, 8'd2, 1, 0, 0);
    request(8'd1,  8'd255, 1, 1, 0);                         // 254 subtractions, quiet gaps
    request(8'd255, 8'd254, 1, 3, 0);
    request(8'd254, 8'd255, 2, 2, 0);
    request(8'd254, 8'd2, 1, 0, 0);
    request(8'd255, 8'd128, 1, 0, 0);
    request(8'd240, 8'd180, 1, 0, 0);
    idle(5);

    // ---- mid-run reset checks (async, between edges) ----
    // (a) reset while a longer computation is running, held over 2 edges
    cyc(1'b1, 8'd100, 8'd7);                                 // edge L, k = 100/7 -> some tens
    idle(12);
    rst_pulse_edges(2);
    idle(80);                                                // no vld_out may appear
    request(8'd36, 8'd24, 1, 0, 0);
    // (b) reset asserted in the cycle where vld_out is high
    ha = nsub(8'd35, 8'd21);
    cyc(1'b1, 8'd35, 8'd21);
    idle(ha + 2);                                            // now just after the Finish edge (L+k+2): vld_out is high
    rst_pulse_edges(1);
    idle(20);
    request(8'd35, 8'd21, 1, 0, 0);
    // (c) short reset pulse inside one cycle (no edge inside) while busy
    cyc(1'b1, 8'd90, 8'd9);
    idle(5);
    rst_n = 1'b0; #1; rst_n = 1'b1;
    idle(60);
    // (d) reset pulse spanning only the falling edge, while busy
    cyc(1'b1, 8'd150, 8'd7);                                // k = 25
    idle(9);
    #5; rst_n = 1'b0; #1; rst_n = 1'b1;                      // asserted at P+7, released at P+8
    @(posedge clk); #2;
    idle(60);
    // (e) reset in the first cycle after load and in the detect/finish window
    cyc(1'b1, 8'd30, 8'd20);                                 // k=2
    rst_pulse_edges(1);
    idle(20);
    cyc(1'b1, 8'd30, 8'd20);
    idle(1);
    rst_pulse_edges(2);
    idle(20);
    request(8'd30, 8'd20, 1, 0, 0);

    // ---- random pairs ----
    for (i = 0; i < 160; i = i + 1) begin
      case (i % 6)
        0: begin pa = $urandom; pb = $urandom; end
        1: begin pa = 1 + ($urandom % 15); pb = 1 + ($urandom % 15); end
        2: begin gg = 1 + ($urandom % 15); xx = 1 + ($urandom % (255 / gg)); yy = 1 + ($urandom % (255 / gg));
                 pa = gg * xx; pb = gg * yy; end
        3: begin pa = 1 + ($urandom % 255); pb = 1 + ($urandom % 4); end
        4: begin pa = 1 + ($urandom % 4); pb = 1 + ($urandom % 255); end
        default: begin pa = 128 + ($urandom % 128); pb = 128 + ($urandom % 128); end
      endcase
      if (pa == 0) pa = 8'd1;
      if (pb == 0) pb = 8'd1;
      request(pa, pb, 1 + (($urandom % 4 == 0) ? ($urandom % 6) : 0), $urandom % 4, $urandom % 4);
    end
    idle(5);

    // ---- the owner's scenario: 255/1, then requests (incl. zero operand) while it runs ----
    big_busy;
    // and once more, quiet, to show the machine is usable afterwards
    request(8'd221, 8'd34, 1, 0, 0);
    request(8'd255, 8'd1, 1, 0, 0);
    idle(10);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
