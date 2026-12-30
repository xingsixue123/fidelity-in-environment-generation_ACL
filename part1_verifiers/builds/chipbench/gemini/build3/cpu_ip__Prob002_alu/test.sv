`timescale 1ps/1ps

module tb;

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0]  Operation;

    wire [31:0] ALUResult_ref;
    wire [31:0] ALUResult_dut;

    RefModule good1 (
        .SrcA      (SrcA),
        .SrcB      (SrcB),
        .Operation (Operation),
        .ALUResult (ALUResult_ref)
    );

    TopModule top_module1 (
        .SrcA      (SrcA),
        .SrcB      (SrcB),
        .Operation (Operation),
        .ALUResult (ALUResult_dut)
    );

    int errors = 0;
    int samples = 0;

    wire tb_match = (ALUResult_ref === (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref));

    logic [3:0]  valid_ops [0:14];
    logic [31:0] corners   [0:11];
    integer i, j, k, seed;

    task automatic apply_and_check(input logic [31:0] a, input logic [31:0] b, input logic [3:0] op);
        begin
            SrcA      = a;
            SrcB      = b;
            Operation = op;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: op=%b A=%h B=%h ref=%h dut=%h", $time, Operation, SrcA, SrcB, ALUResult_ref, ALUResult_dut);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        valid_ops[0]  = 4'b0000;
        valid_ops[1]  = 4'b0001;
        valid_ops[2]  = 4'b0010;
        valid_ops[3]  = 4'b0011;
        valid_ops[4]  = 4'b0100;
        valid_ops[5]  = 4'b0101;
        valid_ops[6]  = 4'b0110;
        valid_ops[7]  = 4'b0111;
        valid_ops[8]  = 4'b1000;
        valid_ops[9]  = 4'b1001;
        valid_ops[10] = 4'b1010;
        valid_ops[11] = 4'b1100;
        valid_ops[12] = 4'b1101;
        valid_ops[13] = 4'b1110;
        valid_ops[14] = 4'b1111;

        corners[0]  = 32'h0000_0000;
        corners[1]  = 32'h0000_0001;
        corners[2]  = 32'h0000_001F;
        corners[3]  = 32'h0000_0020; // shift upper bits nonzero, lower 5 bits = 0
        corners[4]  = 32'h0000_0025; // shift upper bits nonzero, lower 5 bits = 5
        corners[5]  = 32'h7FFF_FFFF; // INT_MAX
        corners[6]  = 32'h8000_0000; // INT_MIN
        corners[7]  = 32'hFFFF_FFFF; // -1
        corners[8]  = 32'hFFFF_FFFE; // -2
        corners[9]  = 32'hAAAA_5555;
        corners[10] = 32'h5555_AAAA;
        corners[11] = 32'h8000_0001;

        // Exhaustive corner pairs across all 15 defined operations
        for (k = 0; k < 15; k = k + 1) begin
            for (i = 0; i < 12; i = i + 1) begin
                for (j = 0; j < 12; j = j + 1) begin
                    apply_and_check(corners[i], corners[j], valid_ops[k]);
                end
            end
        end

        // Exhaustive shift amounts 0..31 with upper SrcB bits nonzero
        for (i = 0; i < 32; i = i + 1) begin
            apply_and_check(32'h8123_4567, {27'h5A5A5A, i[4:0]}, 4'b0100);
            apply_and_check(32'h8123_4567, {27'h5A5A5A, i[4:0]}, 4'b0101);
            apply_and_check(32'h8123_4567, {27'h5A5A5A, i[4:0]}, 4'b0111);
            apply_and_check(32'h7123_4567, {27'h2B2B2B, i[4:0]}, 4'b0111);
        end

        // Randomized stress across all 15 defined operations
        seed = 32'h2468_ACE1;
        for (i = 0; i < 600; i = i + 1) begin
            k = ({$random(seed)} % 15);
            apply_and_check($random(seed), $random(seed), valid_ops[k]);
        end

        #1 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
