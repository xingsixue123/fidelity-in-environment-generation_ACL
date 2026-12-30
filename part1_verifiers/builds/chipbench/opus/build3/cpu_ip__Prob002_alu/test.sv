`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    logic [31:0] ALUResult_ref;
    logic [31:0] ALUResult_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_ALUResult = 0, errortime_ALUResult = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    logic [31:0] corner [0:9];
    initial begin
        corner[0] = 32'h0;         corner[1] = 32'h1;         corner[2] = 32'h2;
        corner[3] = 32'hffff_ffff; corner[4] = 32'hffff_fffe; corner[5] = 32'h8000_0000;
        corner[6] = 32'h7fff_ffff; corner[7] = 32'h8000_0001; corner[8] = 32'h0000_001f;
        corner[9] = 32'h1234_5678;
    end

    RefModule good1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref) );

    TopModule top_module1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref) === ALUResult_ref)) begin
                if (errors_ALUResult == 0) errortime_ALUResult = $time;
                errors_ALUResult++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output ALUResult: expected %h, got %h", $time, ALUResult_ref, ALUResult_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        SrcA = 0; SrcB = 0; Operation = 0;
        @(negedge clk); check_en = 1'b1;
        // corner operands for every operation
        for (int op = 0; op < 16; op++) begin
            for (int i = 0; i < 10; i++) begin
                for (int j = 0; j < 10; j++) begin
                    Operation = op[3:0]; SrcA = corner[i]; SrcB = corner[j];
                    @(negedge clk);
                end
            end
        end
        // shifts with every shift amount and random upper SrcB bits
        for (int op = 4; op < 8; op++) begin
            for (int s = 0; s < 32; s++) begin
                Operation = (op == 6) ? 4'b0111 : op[3:0];
                SrcA = (s & 1) ? 32'h8000_0000 | $urandom : $urandom & 32'h7fff_ffff;
                SrcB = {$urandom} << 5 | s;
                @(negedge clk);
            end
        end
        // random
        repeat (4000) begin
            Operation = $urandom;
            SrcA = $urandom;
            case ($urandom_range(0, 5))
                0: SrcB = SrcA;
                1: SrcB = SrcA + ($urandom_range(0, 2) - 1);
                2: SrcB = ~SrcA;
                default: SrcB = $urandom;
            endcase
            if ($urandom_range(0, 7) == 0) SrcA = corner[$urandom_range(0, 9)];
            @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_ALUResult) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ALUResult", errors_ALUResult, errortime_ALUResult);
        else $display("Hint: Output '%s' has no mismatches.", "ALUResult");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
