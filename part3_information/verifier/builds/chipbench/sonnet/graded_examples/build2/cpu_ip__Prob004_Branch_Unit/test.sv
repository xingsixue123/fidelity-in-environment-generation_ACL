`timescale 1ns/1ps
// Combinational branch unit. Two vectors per clock period (inputs change 1ns after posedge / 1ns after negedge);
// all outputs compared 1ns and 2ns after each change and at posedge+4 / posedge+9.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg  [8:0]  Cur_PC;
    reg  [31:0] Imm, AluResult;
    reg         JalrSel, Branch;
    wire [31:0] r_PC_Imm, r_PC_Four, r_BrPC, d_PC_Imm, d_PC_Four, d_BrPC;
    wire        r_PcSel, d_PcSel;

    RefModule ref_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(r_PC_Imm), .PC_Four(r_PC_Four), .BrPC(r_BrPC), .PcSel(r_PcSel));
    TopModule dut_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(d_PC_Imm), .PC_Four(d_PC_Four), .BrPC(d_BrPC), .PcSel(d_PcSel));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel} !== {d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d pc=%h imm=%h jalr=%b br=%b alu=%h ref={%h %h %h %b} dut={%h %h %h %b}",
                    $time, tag, Cur_PC, Imm, JalrSel, Branch, AluResult, r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel,
                    d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    reg phase = 0;
    task automatic vec(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
        begin
            if (!phase) begin @(posedge clk); end else begin @(negedge clk); end
            phase = ~phase;
            #1 Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
            #1 check(3);
            #1 check(4);
        end
    endtask

    localparam NI = 16;
    reg [31:0] iv [0:NI-1];
    integer i, j, k, p, m;
    reg [31:0] x, y;

    function automatic [31:0] rnd32(input integer kind);
        reg [31:0] v;
        begin
            v = $urandom;
            case (kind % 6)
                0: rnd32 = v;
                1: rnd32 = {23'h7FFFFF, v[8:0]};                // small negative
                2: rnd32 = {23'd0, v[8:0]};                     // small positive
                3: rnd32 = 32'hFFFF_FFFF - (v & 32'hF);
                4: rnd32 = 32'h8000_0000 | (v & 32'hFF);
                default: rnd32 = v & $urandom;
            endcase
        end
    endfunction

    initial begin
        iv[0]=32'd0; iv[1]=32'd1; iv[2]=32'd4; iv[3]=32'hFFFF_FFFF; iv[4]=32'hFFFF_FFFC; iv[5]=32'h8000_0000;
        iv[6]=32'h7FFF_FFFF; iv[7]=32'h0000_01FF; iv[8]=32'h0000_0200; iv[9]=32'hFFFF_FE00; iv[10]=32'hFFFF_FE01;
        iv[11]=32'hFFFF_FF00; iv[12]=32'h0000_0100; iv[13]=32'h8000_01FF; iv[14]=32'hDEAD_BEEF; iv[15]=32'h0000_0FFC;
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        @(posedge clk);

        // 1) every Cur_PC x every (JalrSel, Branch, AluResult[0]) x immediate corners (random upper AluResult bits)
        for (p = 0; p < 512; p = p + 1)
            for (m = 0; m < 8; m = m + 1) begin
                k = $urandom % NI;
                x = $urandom;
                vec(p[8:0], iv[k], m[2], m[1], {x[31:1], m[0]});
            end
        // 2) corner Cur_PC x all immediate corners x all control combos
        for (i = 0; i < NI; i = i + 1)
            for (p = 0; p < 6; p = p + 1)
                for (m = 0; m < 8; m = m + 1) begin
                    case (p)
                        0: j = 0; 1: j = 4; 2: j = 255; 3: j = 256; 4: j = 508; default: j = 511;
                    endcase
                    x = ($urandom % 3 == 0) ? 32'hFFFF_FFFF : $urandom;
                    vec(j[8:0], iv[i], m[2], m[1], {x[31:1], m[0]});
                end
        // 3) AluResult corners with bit0 patterns (bit0=0 with other bits set, bit0=1 with others clear)
        for (i = 0; i < NI; i = i + 1)
            for (m = 0; m < 8; m = m + 1) begin
                vec($urandom, $urandom, m[2], m[1], iv[i]);
                vec($urandom, $urandom, m[2], m[1], iv[i] ^ 32'h1);
            end
        // 4) Imm = -Cur_PC (result zero / wrap), Imm = -Cur_PC-4 etc.
        for (p = 0; p < 512; p = p + 1) begin
            vec(p[8:0], -{23'd0, p[8:0]}, 0, 1, 32'h1);
            vec(p[8:0], -{23'd0, p[8:0]} - 32'd4, 0, 1, 32'h1);
            vec(p[8:0], 32'hFFFF_FFFC - {23'd0, p[8:0]}, 1, 1, 32'h3);
        end
        // 5) random
        for (i = 0; i < 20000; i = i + 1) begin
            x = rnd32($urandom);
            y = rnd32($urandom);
            vec($urandom, x, $urandom % 2, $urandom % 2, y);
        end
        // 6) single-input toggles from a fixed base (one control input changes at a time)
        for (i = 0; i < 300; i = i + 1) begin
            x = rnd32($urandom); y = rnd32($urandom); p = $urandom % 512;
            vec(p[8:0], x, 0, 1, y | 32'h1);
            vec(p[8:0], x, 1, 1, y | 32'h1);
            vec(p[8:0], x, 0, 1, y | 32'h1);
            vec(p[8:0], x, 0, 0, y | 32'h1);
            vec(p[8:0], x, 0, 1, y & ~32'h1);
            vec(p[8:0], x, 0, 1, y | 32'h1);
            vec(p[8:0], x, 1, 0, y & ~32'h1);
        end
        @(posedge clk); #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
