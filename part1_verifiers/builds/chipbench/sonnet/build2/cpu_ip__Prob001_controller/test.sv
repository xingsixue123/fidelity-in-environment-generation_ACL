module tb;
    integer errors  = 0;
    integer samples = 0;

    reg  [6:0] Opcode;
    wire r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_Branch, r_JalrSel;
    wire [1:0] r_ALUOp, r_RWSel;
    wire d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_Branch, d_JalrSel;
    wire [1:0] d_ALUOp, d_RWSel;

    RefModule good1 (
        .Opcode(Opcode), .ALUSrc(r_ALUSrc), .MemtoReg(r_MemtoReg), .RegWrite(r_RegWrite),
        .MemRead(r_MemRead), .MemWrite(r_MemWrite), .ALUOp(r_ALUOp), .Branch(r_Branch),
        .JalrSel(r_JalrSel), .RWSel(r_RWSel));
    TopModule top_module1 (
        .Opcode(Opcode), .ALUSrc(d_ALUSrc), .MemtoReg(d_MemtoReg), .RegWrite(d_RegWrite),
        .MemRead(d_MemRead), .MemWrite(d_MemWrite), .ALUOp(d_ALUOp), .Branch(d_Branch),
        .JalrSel(d_JalrSel), .RWSel(d_RWSel));

    function automatic known(input [6:0] op);
        case (op)
            7'b0110011, 7'b0010011, 7'b0000011, 7'b0100011, 7'b1100011,
            7'b1101111, 7'b1100111, 7'b0110111, 7'b0010111: known = 1'b1;
            default: known = 1'b0;
        endcase
    endfunction

    task automatic check;
        reg bad;
        begin
            samples = samples + 1;
            bad = (r_ALUSrc !== d_ALUSrc);   // ALUSrc is specified for every opcode
            if (known(Opcode)) begin
                if ({r_RegWrite, r_MemRead, r_MemWrite, r_ALUOp, r_Branch, r_JalrSel} !==
                    {d_RegWrite, d_MemRead, d_MemWrite, d_ALUOp, d_Branch, d_JalrSel})
                    bad = 1'b1;
                // MemtoReg only distinguishes ALU data (R/I) from memory data (LW); for JAL/JALR/LUI/AUIPC the write-back
                // data is selected by RWSel and SW/BR do not write a register -> MemtoReg unspecified there.
                if ((Opcode == 7'b0110011 || Opcode == 7'b0010011 || Opcode == 7'b0000011) && r_MemtoReg !== d_MemtoReg)
                    bad = 1'b1;
                // RWSel selects the write-back source: unspecified for SW and BR (no register write)
                if (Opcode != 7'b0100011 && Opcode != 7'b1100011 && r_RWSel !== d_RWSel)
                    bad = 1'b1;
            end
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t Opcode=%b ref{ALUSrc=%b MtoR=%b RW=%b MR=%b MW=%b ALUOp=%b Br=%b Jalr=%b RWSel=%b} dut{%b %b %b %b %b %b %b %b %b}",
                        $time, Opcode, r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_ALUOp, r_Branch, r_JalrSel, r_RWSel,
                        d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_ALUOp, d_Branch, d_JalrSel, d_RWSel);
            end
        end
    endtask

    task automatic apply(input [6:0] op);
        begin
            Opcode = op;
            #1 check;
            #3 check;
        end
    endtask

    integer i, seed;
    reg [6:0] prev;
    initial begin
        seed = 32'h1234abcd;
        Opcode = 7'b0;
        #1;
        for (i = 0; i < 128; i = i + 1) apply(i[6:0]);
        for (i = 127; i >= 0; i = i - 1) apply(i[6:0]);
        // alternate known/unknown to expose latch-like behaviour
        for (i = 0; i < 128; i = i + 1) begin
            apply(7'b0000011);
            apply(i[6:0]);
            apply(7'b1101111);
            apply(i[6:0]);
        end
        for (i = 0; i < 3000; i = i + 1) apply($random(seed));
        $finish;
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
