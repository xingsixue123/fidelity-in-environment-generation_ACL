`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst;
  reg [31:0] excepttype_i, cp0_epc_i;
  reg        stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;

  wire [31:0] r_new_pc, d_new_pc;
  wire        r_flush, d_flush;
  wire [5:0]  r_stall, d_stall;

  RefModule rm (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                .new_pc(r_new_pc), .flush(r_flush), .stall(r_stall));
  TopModule dut (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                 .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                 .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                 .new_pc(d_new_pc), .flush(d_flush), .stall(d_stall));

  function is_listed(input [31:0] e);
    is_listed = (e == 32'h1) || (e == 32'h8) || (e == 32'hA) || (e == 32'hD) || (e == 32'hC) || (e == 32'hE);
  endfunction

  // new_pc is specified for: reset (0), the six listed exception types, and the idle state
  // (no exception, no stall request -> 0).  It is NOT specified while only a stall is requested
  // nor for other non-zero exception types, so it is masked there.
  reg        npc_cared;
  reg        any_stall;
  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        any_stall = stallreq_from_if | stallreq_from_id | stallreq_from_ex | stallreq_from_mem;
        npc_cared = rst | is_listed(excepttype_i) | ((excepttype_i == 32'd0) & ~any_stall);
        samples = samples + 1;
        if ({r_flush, r_stall} !== {d_flush, d_stall} || (npc_cared && (r_new_pc !== d_new_pc))) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b | ref npc=%h fl=%b st=%b | dut npc=%h fl=%b st=%b",
                     $time, rst, excepttype_i, cp0_epc_i, stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem,
                     r_new_pc, r_flush, r_stall, d_new_pc, d_flush, d_stall);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input r, input [31:0] exc, input [31:0] epc, input rif, input rid, input rex, input rmem);
    begin
      @(posedge clk); #1;
      rst = r; excepttype_i = exc; cp0_epc_i = epc;
      stallreq_from_if = rif; stallreq_from_id = rid; stallreq_from_ex = rex; stallreq_from_mem = rmem;
      chk_en = 1;
    end
  endtask

  reg [31:0] excs [0:511];
  integer nexc;
  reg [31:0] epcs [0:7];
  integer i, j, k, r, q, e;
  reg [31:0] x, y;
  reg [3:0] rq;

  initial begin
    // ---- exception value pool
    nexc = 0;
    excs[nexc] = 32'h0; nexc = nexc + 1;
    for (i = 1; i < 40; i = i + 1) begin excs[nexc] = i; nexc = nexc + 1; end          // small values incl. the 6 listed
    for (i = 0; i < 32; i = i + 1) begin excs[nexc] = 32'd1 << i; nexc = nexc + 1; end   // one-hot
    for (i = 0; i < 32; i = i + 1) begin excs[nexc] = ~(32'd1 << i); nexc = nexc + 1; end // all-but-one
    for (i = 0; i < 6; i = i + 1) begin
      case (i) 0: x = 32'h1; 1: x = 32'h8; 2: x = 32'hA; 3: x = 32'hD; 4: x = 32'hC; default: x = 32'hE; endcase
      for (j = 4; j < 32; j = j + 1) begin excs[nexc] = x | (32'd1 << j); nexc = nexc + 1; end   // listed + one extra high bit
    end
    excs[nexc] = 32'hFFFFFFFF; nexc = nexc + 1;
    excs[nexc] = 32'h80000001; nexc = nexc + 1;
    excs[nexc] = 32'h00000100; nexc = nexc + 1;
    excs[nexc] = 32'h0000000F; nexc = nexc + 1;
    excs[nexc] = 32'h000000E0; nexc = nexc + 1;
    epcs[0] = 32'h00000000; epcs[1] = 32'hFFFFFFFF; epcs[2] = 32'h00000040; epcs[3] = 32'h00000020;
    epcs[4] = 32'h80000000; epcs[5] = 32'hA5A5A5A5; epcs[6] = 32'h12345678; epcs[7] = 32'h0000000E;

    // ---- 1) every request combination x rst x exception pool, a few epc values
    for (r = 0; r < 2; r = r + 1)
      for (q = 0; q < 16; q = q + 1)
        for (e = 0; e < nexc; e = e + 1)
          apply(r[0], excs[e], epcs[(e + q) % 8], q[0], q[1], q[2], q[3]);

    // ---- 2) listed exceptions with every epc, every request combination, around exception edges
    for (i = 0; i < 6; i = i + 1) begin
      case (i) 0: x = 32'h1; 1: x = 32'h8; 2: x = 32'hA; 3: x = 32'hD; 4: x = 32'hC; default: x = 32'hE; endcase
      for (k = 0; k < 8; k = k + 1)
        for (q = 0; q < 16; q = q + 1) begin
          apply(1'b0, 32'd0, epcs[k], q[0], q[1], q[2], q[3]);
          apply(1'b0, x, epcs[k], q[0], q[1], q[2], q[3]);
          apply(1'b0, 32'd0, epcs[k], q[0], q[1], q[2], q[3]);
        end
    end

    // ---- 3) random with different densities
    for (i = 0; i < 40000; i = i + 1) begin
      rq = $urandom;
      case ($urandom % 6)
        0: y = excs[$urandom % nexc];
        1: y = 32'd0;
        2: y = 32'd0;
        3: y = $urandom;
        4: y = (32'd1 << ($urandom % 32)) | ($urandom % 4 == 0 ? 32'h1 << ($urandom % 4) : 32'd0);
        default: y = excs[$urandom % 8];
      endcase
      x = ($urandom % 3 == 0) ? epcs[$urandom % 8] : $urandom;
      apply(($urandom % 8) == 0, y, x, rq[0], rq[1], rq[2], rq[3]);
    end
    // ---- 4) cp0_epc changes while ERET is held (must follow combinationally), stall requests toggle while idle
    for (i = 0; i < 4000; i = i + 1)
      apply(1'b0, 32'hE, $urandom, $urandom, $urandom, $urandom, $urandom);
    for (i = 0; i < 4000; i = i + 1)
      apply(1'b0, 32'h0, $urandom, $urandom, $urandom, $urandom, $urandom);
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
