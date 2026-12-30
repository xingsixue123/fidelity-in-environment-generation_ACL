`timescale 1 ps/1 ps

module tb();
    logic [31:0] SrcA, SrcB;
    logic [3:0]  Operation;
    logic [31:0] ALUResult_ref, ALUResult_dut;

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

    wire tb_match = (ALUResult_ref === (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref));

    int errors = 0;
    int samples = 0;

    logic [3:0]  VALID_OPS [0:14];
    logic [31:0] CORNERS   [0:11];

    task automatic apply_and_check(input logic [3:0] op, input logic [31:0] a, input logic [31:0] b);
        begin
            Operation = op;
            SrcA = a;
            SrcB = b;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: Op=%b A=%h B=%h ref=%h dut=%h", $time, op, a, b, ALUResult_ref, ALUResult_dut);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        int k, i, j;
        VALID_OPS[0]  = 4'b0000; VALID_OPS[1]  = 4'b0001; VALID_OPS[2]  = 4'b0010; VALID_OPS[3]  = 4'b0011;
        VALID_OPS[4]  = 4'b0100; VALID_OPS[5]  = 4'b0101; VALID_OPS[6]  = 4'b0110; VALID_OPS[7]  = 4'b0111;
        VALID_OPS[8]  = 4'b1000; VALID_OPS[9]  = 4'b1001; VALID_OPS[10] = 4'b1010;
        VALID_OPS[11] = 4'b1100; VALID_OPS[12] = 4'b1101; VALID_OPS[13] = 4'b1110; VALID_OPS[14] = 4'b1111;

        CORNERS[0]  = 32'h0000_0000; CORNERS[1]  = 32'h0000_0001; CORNERS[2]  = 32'h0000_0002;
        CORNERS[3]  = 32'h0000_001F; CORNERS[4]  = 32'h0000_0020; CORNERS[5]  = 32'h7FFF_FFFF;
        CORNERS[6]  = 32'h8000_0000; CORNERS[7]  = 32'h8000_0001; CORNERS[8]  = 32'hFFFF_FFFE;
        CORNERS[9]  = 32'hFFFF_FFFF; CORNERS[10] = 32'hAAAA_5555; CORNERS[11] = 32'h5555_AAAA;
        // All 15 valid ops x all 12x12 corner operand pairs
        for (k = 0; k < 15; k++) begin
            for (i = 0; i < 12; i++) begin
                for (j = 0; j < 12; j++) begin
                    apply_and_check(VALID_OPS[k], CORNERS[i], CORNERS[j]);
                end
            end
        end
        // Shift tests covering every shift amount 0..31 with high bits of SrcB non-zero
        for (i = 0; i < 32; i++) begin
            apply_and_check(4'b0100, 32'h8123_4567, {27'h5A5A5A5, i[4:0]});
            apply_and_check(4'b0101, 32'h8123_4567, {27'h5A5A5A5, i[4:0]});
            apply_and_check(4'b0111, 32'h8123_4567, {27'h5A5A5A5, i[4:0]});
            apply_and_check(4'b0111, 32'h7123_4567, {27'h5A5A5A5, i[4:0]});
        end
        // Randomized stress across all 15 valid ops
        for (i = 0; i < 600; i++) begin
            apply_and_check(VALID_OPS[$urandom_range(0, 14)], $urandom, $urandom);
        end
        $finish;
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
