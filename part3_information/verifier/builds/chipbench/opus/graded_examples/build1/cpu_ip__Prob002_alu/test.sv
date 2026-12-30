`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic [31:0] SrcA,
    output logic [31:0] SrcB,
    output logic [3:0]  Operation
);
    logic [31:0] corner [0:11];
    logic [31:0] ra, rb;

    function automatic logic [31:0] tb_rand_operand();
        case ($urandom_range(0, 7))
            0:       return 32'h0;
            1:       return 32'hFFFFFFFF;
            2:       return 32'h80000000 | ($urandom_range(0, 3));
            3:       return 32'h7FFFFFFF - ($urandom_range(0, 3));
            4:       return $urandom_range(0, 40);
            5:       return -$urandom_range(0, 40);
            default: return $urandom;
        endcase
    endfunction

    initial begin
        corner[0]  = 32'h00000000; corner[1]  = 32'h00000001; corner[2]  = 32'hFFFFFFFF; corner[3]  = 32'h80000000;
        corner[4]  = 32'h7FFFFFFF; corner[5]  = 32'h0000001F; corner[6]  = 32'h00000020; corner[7]  = 32'h00000021;
        corner[8]  = 32'hFFFFFFE3; corner[9]  = 32'hA5A5A5A5; corner[10] = 32'h5A5A5A5A; corner[11] = 32'h80000001;

        SrcA <= 32'h0; SrcB <= 32'h0; Operation <= 4'b0000;

        // Directed: every operation code (incl. the undefined 4'b1011) on all pairs of corner operands
        for (int op = 0; op < 16; op++)
            for (int i = 0; i < 12; i++)
                for (int j = 0; j < 12; j++) begin
                    @(posedge clk);
                    Operation <= op[3:0]; SrcA <= corner[i]; SrcB <= corner[j];
                end

        // Shifts (SLL, SRL, SRA): every shift amount, first with random non-zero upper bits in SrcB
        for (int k = 0; k < 3; k++)
            for (int s = 0; s < 32; s++) begin
                @(posedge clk);
                Operation <= (k == 0) ? 4'b0100 : (k == 1) ? 4'b0101 : 4'b0111;
                ra = $urandom;
                ra[31] = s[0];
                rb = $urandom;
                if (rb[31:5] == 27'd0) rb[5] = 1'b1;
                rb[4:0] = s[4:0];
                SrcA <= ra; SrcB <= rb;
                @(posedge clk);
                SrcB <= {27'd0, s[4:0]};
            end

        // Random: biased operands (equal operands, sign boundaries, small values)
        repeat (3000) begin
            @(posedge clk);
            ra = tb_rand_operand();
            rb = ($urandom_range(0, 4) == 0) ? ra : tb_rand_operand();   // ~20% equal operands
            Operation <= $urandom; SrcA <= ra; SrcB <= rb;
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_ALUResult;
        int errortime_ALUResult;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [31:0] SrcA, SrcB;
    logic [3:0]  Operation;
    logic [31:0] ALUResult_ref, ALUResult_dut;

    stimulus_gen stim1 (.clk, .SrcA, .SrcB, .Operation);
    RefModule good1 (.SrcA, .SrcB, .Operation, .ALUResult(ALUResult_ref));
    TopModule top_module1 (.SrcA, .SrcB, .Operation, .ALUResult(ALUResult_dut));

    // X/Z in the reference output means "don't care" (undefined Operation 4'b1011);
    // X/Z in the DUT output where the reference is known is a mismatch.
    wire tb_match = ( { ALUResult_ref } === ( { ALUResult_ref } ^ { ALUResult_dut } ^ { ALUResult_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (ALUResult_ref !== (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref)) begin
            if (stats1.errors_ALUResult == 0) stats1.errortime_ALUResult = $time;
            stats1.errors_ALUResult++;
        end
        #1;
    end

    final begin
        if (stats1.errors_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", stats1.errors_ALUResult, stats1.errortime_ALUResult);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
