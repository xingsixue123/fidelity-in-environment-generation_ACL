module tb;
    integer errors  = 0;
    integer samples = 0;

    reg  [8:0]  Cur_PC;
    reg  [31:0] Imm;
    reg         JalrSel, Branch;
    reg  [31:0] AluResult;
    wire [31:0] r_PC_Imm, r_PC_Four, r_BrPC;
    wire        r_PcSel;
    wire [31:0] d_PC_Imm, d_PC_Four, d_BrPC;
    wire        d_PcSel;

    RefModule good1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(r_PC_Imm), .PC_Four(r_PC_Four), .BrPC(r_BrPC), .PcSel(r_PcSel));
    TopModule top_module1 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(d_PC_Imm), .PC_Four(d_PC_Four), .BrPC(d_BrPC), .PcSel(d_PcSel));

    task automatic check;
        begin
            samples = samples + 1;
            if ({r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel} !== {d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t PC=%h Imm=%h J=%b B=%b Alu=%h ref{%h %h %h %b} dut{%h %h %h %b}",
                        $time, Cur_PC, Imm, JalrSel, Branch, AluResult,
                        r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel, d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel);
            end
        end
    endtask

    task automatic apply(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
        begin
            Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
            #1 check;
            #3 check;
        end
    endtask

    reg [31:0] corner [0:15];
    integer i, j, k, seed;
    initial begin
        seed = 32'h5eed1234;
        corner[0]  = 32'h0; corner[1]  = 32'h1; corner[2]  = 32'hFFFFFFFF; corner[3]  = 32'h80000000;
        corner[4]  = 32'h7FFFFFFF; corner[5]  = 32'h4; corner[6]  = 32'hFFFFFFFC; corner[7]  = 32'h000001FF;
        corner[8]  = 32'hFFFFFE00; corner[9]  = 32'hFFFFFE01; corner[10] = 32'h00000200; corner[11] = 32'h80000001;
        corner[12] = 32'hFFFFFFFE; corner[13] = 32'h00000100; corner[14] = 32'h12345678; corner[15] = 32'hCAFEBABF;
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        #1;
        // every Cur_PC (incl. 9-bit extremes) with all control combos and corner Imm/AluResult values
        for (i = 0; i < 512; i = i + 1)
            for (k = 0; k < 4; k = k + 1) begin
                apply(i[8:0], corner[(i + k * 5) % 16],  k[1], k[0], corner[(i * 3 + k) % 16] | 32'h1);
                apply(i[8:0], corner[(i + k * 7) % 16],  k[1], k[0], corner[(i * 5 + k) % 16] & 32'hFFFFFFFE);
            end
        // full cross of controls x corner Imm x corner AluResult for several PCs
        for (i = 0; i < 4; i = i + 1)
            for (j = 0; j < 16; j = j + 1)
                for (k = 0; k < 16; k = k + 1) begin
                    apply(9'h000, corner[j], i[1], i[0], corner[k]);
                    apply(9'h1FF, corner[j], i[1], i[0], corner[k]);
                    apply(9'h0A5, corner[j], i[1], i[0], corner[k]);
                    apply(9'h100, corner[j], i[1], i[0], corner[k]);
                end
        // random
        for (i = 0; i < 6000; i = i + 1)
            apply($random(seed), $random(seed), $random(seed), $random(seed), $random(seed));
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
