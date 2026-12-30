`timescale 1ns/1ps
// Combinational controller testbench: every input vector is applied, then outputs are compared at +1, +3 and +9.
// Vectors are visited in many different orders so that stale-value/latch behaviour is exposed.
module tb;
  reg         rst;
  reg  [31:0] exc, epc;
  reg         sif, sid, sex, smem;
  wire [31:0] pc_r, pc_d;
  wire        fl_r, fl_d;
  wire [5:0]  st_r, st_d;

  RefModule u_ref (.rst(rst), .excepttype_i(exc), .cp0_epc_i(epc), .stallreq_from_if(sif), .stallreq_from_id(sid),
                   .stallreq_from_ex(sex), .stallreq_from_mem(smem), .new_pc(pc_r), .flush(fl_r), .stall(st_r));
  TopModule u_dut (.rst(rst), .excepttype_i(exc), .cp0_epc_i(epc), .stallreq_from_if(sif), .stallreq_from_id(sid),
                   .stallreq_from_ex(sex), .stallreq_from_mem(smem), .new_pc(pc_d), .flush(fl_d), .stall(st_d));

  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [38:0] r, input [38:0] d);
    integer i;
    begin
      if (^r !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 39; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({pc_r, fl_r, st_r}, {pc_d, fl_d, st_d})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b exc=%h epc=%h stallreq(if,id,ex,mem)=%b%b%b%b | ref pc=%h fl=%b st=%b | dut pc=%h fl=%b st=%b",
                   $time, rst, exc, epc, sif, sid, sex, smem, pc_r, fl_r, st_r, pc_d, fl_d, st_d);
      end
    end
  endtask

  task automatic apply(input r, input [31:0] e, input [31:0] p, input [3:0] s);
    begin
      rst = r; exc = e; epc = p; {sif, sid, sex, smem} = s;
      #1 check;
      #2 check;
      #6 check;
      #1;
    end
  endtask

  reg [31:0] etab [0:15];
  reg [31:0] ptab [0:4];
  initial begin
    etab[0]  = 32'h00000000; etab[1]  = 32'h00000001; etab[2]  = 32'h00000008; etab[3]  = 32'h0000000a;
    etab[4]  = 32'h0000000c; etab[5]  = 32'h0000000d; etab[6]  = 32'h0000000e; etab[7]  = 32'h00000002;
    etab[8]  = 32'h00000009; etab[9]  = 32'h0000000b; etab[10] = 32'h0000000f; etab[11] = 32'h00000101;
    etab[12] = 32'h00000108; etab[13] = 32'h8000000e; etab[14] = 32'h0001000a; etab[15] = 32'hFFFFFFFF;
    ptab[0]  = 32'h00000000; ptab[1]  = 32'hFFFFFFFF; ptab[2]  = 32'h12345678; ptab[3]  = 32'h80000004;
    ptab[4]  = 32'h00000040;
  end

  localparam integer NV = 2560;           // 2 (rst) x 16 (excepttype) x 5 (epc) x 16 (stall requests)
  integer seed = 32'h0C0DE008;
  integer i, j, k, v, stride;
  reg [31:0] rr, rr2;

  task automatic apply_idx(input integer ix);
    integer s, e, p, r;
    begin
      s = ix % 16; e = (ix / 16) % 16; p = (ix / 256) % 5; r = ix / 1280;
      apply(r[0], etab[e], ptab[p], s[3:0]);
    end
  endtask

  initial begin
    rst = 1'b1; exc = 32'd0; epc = 32'd0; {sif, sid, sex, smem} = 4'b0;
    #10;
    // pass 1: sequential enumeration of the whole (reduced) input space
    for (i = 0; i < NV; i = i + 1) apply_idx(i);
    // passes 2..: the same space in different (pseudo-random) orders -> many different transitions
    for (k = 0; k < 6; k = k + 1) begin
      case (k) 0: stride = 7; 1: stride = 101; 2: stride = 1019; 3: stride = 1531; 4: stride = 2047; default: stride = 333; endcase
      for (i = 0; i < NV; i = i + 1) apply_idx((i * stride + 17 * k) % NV);
    end
    // all ordered pairs of representative vectors
    for (i = 0; i < 48; i = i + 1)
      for (j = 0; j < 48; j = j + 1) begin
        apply(i % 2, etab[(i / 3) % 16], ptab[(i / 5) % 5], 4'b0001 << ((i / 7) % 4));
        apply(j % 2, etab[(j / 3) % 16], ptab[(j / 5) % 5], 4'b0001 << ((j / 7) % 4));
      end
    // single-bit and two-bit exception codes
    for (i = 0; i < 32; i = i + 1) begin
      apply(1'b0, 32'd1 << i, 32'hCAFE0000 | i, i[3:0]);
      apply(1'b0, 32'd0,      32'hCAFE0000 | i, i[3:0]);
      apply(1'b0, (32'd1 << i) | 32'd8, 32'hBEEF0000 | i, ~i[3:0]);
      apply(1'b0, (32'd1 << i) | 32'd14, 32'hBEEF0000 | i, i[3:0]);
      apply(1'b1, 32'd1 << i, 32'hCAFE0000 | i, i[3:0]);
    end
    // directed: each exception type from each stall-state, and back
    for (i = 0; i < 16; i = i + 1) begin
      apply(1'b0, 32'd0, 32'h0, i[3:0]);
      apply(1'b0, 32'd0, 32'h0, 4'b0000);
      for (j = 0; j < 7; j = j + 1) begin
        apply(1'b0, etab[j], 32'hA5A5_0000 + i, i[3:0]);
        apply(1'b0, 32'd0, 32'hA5A5_0000 + i, i[3:0]);
      end
    end
    // constrained random
    for (i = 0; i < 20000; i = i + 1) begin
      rr = $random(seed); rr2 = $random(seed);
      case (rr[2:0])
        0, 1, 2: v = 0;
        3, 4, 5: v = etab[rr2[11:8]];
        6:       v = $random(seed);
        default: v = 32'd1 << rr2[4:0];
      endcase
      if (rr[4:3] == 0 && rr[2:0] < 3) v = rr2;   // sometimes small random
      apply(rr[9:6] == 0, v, (rr[10]) ? $random(seed) : ptab[rr2[18:16] % 5], rr[14:11]);
    end
    #10;
    $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
