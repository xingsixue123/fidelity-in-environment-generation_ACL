`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] Operation_ref;
    logic [3:0] Operation_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_Operation = 0, errortime_Operation = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    RefModule good1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref) );

    TopModule top_module1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((Operation_ref ^ Operation_dut ^ Operation_ref) === Operation_ref)) begin
                if (errors_Operation == 0) errortime_Operation = $time;
                errors_Operation++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output Operation: expected %h, got %h", $time, Operation_ref, Operation_dut);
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
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        @(negedge clk); check_en = 1'b1;
        for (int i = 0; i < 4096; i++) begin
            {ALUOp, Funct3, Funct7} = i[11:0];
            @(negedge clk);
        end
        repeat (1000) begin
            ALUOp = $urandom; Funct3 = $urandom;
            case ($urandom_range(0, 3))
                0: Funct7 = 7'b0000000;
                1: Funct7 = 7'b0100000;
                default: Funct7 = $urandom;
            endcase
            @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", errors_Operation, errortime_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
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
