// Testbench for the RISC-V main controller (combinational)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg  [6:0] Opcode;
    wire       ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
    wire [1:0] ALUOp_r, RWSel_r;
    wire       ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
    wire [1:0] ALUOp_d, RWSel_d;

    RefModule ref_i (.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r),
                     .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r), .Branch(Branch_r),
                     .JalrSel(JalrSel_r), .RWSel(RWSel_r));
    TopModule dut_i (.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d),
                     .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d), .Branch(Branch_d),
                     .JalrSel(JalrSel_d), .RWSel(RWSel_d));

    localparam W = 13;
    wire [W-1:0] rv = {ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, ALUOp_r, Branch_r, JalrSel_r, RWSel_r};
    wire [W-1:0] dv = {ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, ALUOp_d, Branch_d, JalrSel_d, RWSel_d};

    integer errors  = 0;
    integer samples = 0;

    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs(rv, dv, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t Opcode=%b ref={ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel}=%b dut=%b", $time, Opcode, rv, dv);
            end
        end
    endtask

    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    integer k, j;
    initial begin
        Opcode = 7'b0110011;
        // every opcode value, twice in different orders
        for (k = 0; k < 128; k = k + 1) begin
            tick; Opcode = k[6:0];
        end
        for (k = 127; k >= 0; k = k - 1) begin
            tick; Opcode = k[6:0];
        end
        // the nine real classes in many orders, interleaved with single-bit neighbours of each opcode
        for (k = 0; k < 400; k = k + 1) begin
            tick;
            case ($urandom % 9)
                0: Opcode = 7'b0110011;
                1: Opcode = 7'b0010011;
                2: Opcode = 7'b0000011;
                3: Opcode = 7'b0100011;
                4: Opcode = 7'b1100011;
                5: Opcode = 7'b1101111;
                6: Opcode = 7'b1100111;
                7: Opcode = 7'b0110111;
                8: Opcode = 7'b0010111;
            endcase
            if ($urandom % 3 == 0) begin
                j = $urandom % 7;
                Opcode = Opcode ^ (7'b1 << j);   // opcode that differs in one bit from a real one
            end
        end
        // fully random opcodes
        repeat (500) begin
            tick; Opcode = $urandom;
        end
        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
