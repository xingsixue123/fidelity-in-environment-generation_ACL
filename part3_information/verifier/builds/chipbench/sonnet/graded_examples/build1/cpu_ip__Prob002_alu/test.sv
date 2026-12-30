`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg  [31:0] SrcA, SrcB;
  reg  [3:0]  Operation;
  wire [31:0] res_r, res_d;

  RefModule u_ref (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(res_r));
  TopModule u_dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(res_d));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    integer i;
    reg bad;
    if (chk_en && Operation != 4'b1011) begin   // 4'b1011 is not defined by the prompt
      samples++;
      bad = 0;
      if ($isunknown(res_r)) begin   // ref has X/Z bits: those bits are don't-care
        for (i = 0; i < 32; i++)
          if (res_r[i] !== 1'bx && res_r[i] !== 1'bz && res_r[i] !== res_d[i]) bad = 1;
      end else
        bad = (res_r !== res_d);
      if (bad) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, Operation, SrcA, SrcB, res_r, res_d);
      end
    end
  endtask

  task automatic apply(input [3:0] op, input [31:0] a, input [31:0] b);
    begin
      Operation = op; SrcA = a; SrcB = b;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  // value pools -------------------------------------------------------------------------------------------
  localparam NC = 28;
  reg [31:0] cv [0:NC-1];
  function automatic [31:0] rnd_val(input integer kind);
    reg [31:0] r;
    begin
      r = $urandom;
      case (kind % 8)
        0: rnd_val = r;
        1: rnd_val = r & 32'h0000_00FF;
        2: rnd_val = {r[31], 31'd0} | (r & 32'h0000_001F);
        3: rnd_val = ~(r & 32'h0000_00FF);
        4: rnd_val = cv[r[15:8] % NC];
        5: rnd_val = cv[r[15:8] % NC] + {{28{r[19]}}, r[19:16]} ;
        6: rnd_val = r & $urandom;
        default: rnd_val = r | $urandom;
      endcase
    end
  endfunction

  integer a, b, o, k, s;
  reg [31:0] x, y;
  initial begin
    cv[0]  = 32'h0000_0000; cv[1]  = 32'h0000_0001; cv[2]  = 32'hFFFF_FFFF; cv[3]  = 32'h8000_0000;
    cv[4]  = 32'h7FFF_FFFF; cv[5]  = 32'h8000_0001; cv[6]  = 32'hFFFF_FFFE; cv[7]  = 32'h0000_0002;
    cv[8]  = 32'h0000_001F; cv[9]  = 32'h0000_0020; cv[10] = 32'h0000_003F; cv[11] = 32'h0000_0040;
    cv[12] = 32'hAAAA_AAAA; cv[13] = 32'h5555_5555; cv[14] = 32'h0000_FFFF; cv[15] = 32'hFFFF_0000;
    cv[16] = 32'h0001_0000; cv[17] = 32'h1234_5678; cv[18] = 32'hDEAD_BEEF; cv[19] = 32'h0000_0100;
    cv[20] = 32'hFFFF_FF00; cv[21] = 32'h0000_0010; cv[22] = 32'h0000_0008; cv[23] = 32'h8000_001F;
    cv[24] = 32'h7FFF_FFE0; cv[25] = 32'h0000_0003; cv[26] = 32'h0000_0004; cv[27] = 32'hC000_0000;
    SrcA = 0; SrcB = 0; Operation = 0;
    #1 chk_en = 1;

    // 1) every operation x every pair of corner values (28*28*16 vectors)
    for (o = 0; o < 16; o++)
      for (a = 0; a < NC; a++)
        for (b = 0; b < NC; b++)
          apply(o[3:0], cv[a], cv[b]);

    // 2) shifts: all 32 shift amounts, with random upper bits of SrcB (catches wrong shift-amount width), many SrcA
    for (o = 4; o < 8; o++)
      if (o != 6)
        for (s = 0; s < 32; s++)
          for (k = 0; k < 12; k++) begin
            case (k)
              0: x = 32'h8000_0000;  1: x = 32'hFFFF_FFFF;  2: x = 32'h0000_0001;  3: x = 32'h7FFF_FFFF;
              4: x = 32'h8000_0001;  5: x = 32'hA5A5_5A5A;   default: x = $urandom;
            endcase
            y = $urandom;
            y[4:0] = s[4:0];
            if (k == 8) y[31:5] = 27'd0;
            if (k == 9) y[31:5] = ~27'd0;
            if (k == 10) y[5] = 1'b1;
            if (k == 11) y[5] = 1'b0;
            apply(o[3:0], x, y);
          end

    // 3) comparison / arithmetic boundary neighbourhoods: A vs B = A, A+-1, A+-2, sign-crossing
    for (o = 0; o < 16; o++)
      for (k = 0; k < 600; k++) begin
        x = rnd_val($urandom);
        case ($urandom % 8)
          0: y = x;
          1: y = x + 1;
          2: y = x - 1;
          3: y = ~x;
          4: y = -x;
          5: y = {~x[31], x[30:0]};
          6: y = x ^ (32'h1 << ($urandom % 32));
          default: y = rnd_val($urandom);
        endcase
        apply(o[3:0], x, y);
      end

    // 4) long random phase (random op, mixed operand styles)
    for (k = 0; k < 20000; k++) apply($urandom, rnd_val($urandom), rnd_val($urandom));

    // 5) back-to-back operation changes with identical operands (state-holding / latch detection)
    for (k = 0; k < 2000; k++) begin
      x = rnd_val($urandom); y = rnd_val($urandom);
      apply($urandom, x, y);
      apply($urandom, x, y);
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
