`timescale 1ns/1ns
module tb;

    logic [6:0] Opcode;
    wire ALUSrc_ref;
    wire ALUSrc_dut;
    wire MemtoReg_ref;
    wire MemtoReg_dut;
    wire RegWrite_ref;
    wire RegWrite_dut;
    wire MemRead_ref;
    wire MemRead_dut;
    wire MemWrite_ref;
    wire MemWrite_dut;
    wire [1:0] ALUOp_ref;
    wire [1:0] ALUOp_dut;
    wire Branch_ref;
    wire Branch_dut;
    wire JalrSel_ref;
    wire JalrSel_dut;
    wire [1:0] RWSel_ref;
    wire [1:0] RWSel_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (ALUSrc_ref !== ALUSrc_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (MemtoReg_ref !== MemtoReg_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (RegWrite_ref !== RegWrite_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (MemRead_ref !== MemRead_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (MemWrite_ref !== MemWrite_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (ALUOp_ref !== ALUOp_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (Branch_ref !== Branch_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (JalrSel_ref !== JalrSel_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (RWSel_ref !== RWSel_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask



    RefModule ref_i (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_ref),
        .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref),
        .Branch(Branch_ref),
        .JalrSel(JalrSel_ref),
        .RWSel(RWSel_ref)
    );

    TopModule dut_i (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_dut),
        .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut),
        .Branch(Branch_dut),
        .JalrSel(JalrSel_dut),
        .RWSel(RWSel_dut)
    );

    initial begin
Opcode = 7'h00;
    #1 check();
    repeat (2000) begin
        case ($urandom % 10)
            0: Opcode = 7'h03;
            1: Opcode = 7'h13;
            2: Opcode = 7'h23;
            3: Opcode = 7'h33;
            4: Opcode = 7'h63;
            5: Opcode = 7'h67;
            6: Opcode = 7'h0f;
            7: Opcode = 7'h37;
            8: Opcode = 7'h17;
            default: Opcode = 7'h6f;
        endcase
        #1 check();
    end
    Opcode=7'h03; #1 check(); Opcode=7'h13; #1 check(); Opcode=7'h23; #1 check();
    Opcode=7'h33; #1 check(); Opcode=7'h63; #1 check(); Opcode=7'h67; #1 check();
    Opcode=7'h0f; #1 check(); Opcode=7'h37; #1 check(); Opcode=7'h17; #1 check();
    Opcode=7'h6f; #1 check();
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
