`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [1:0] ALUOp;
    reg  [6:0] Funct7;
    reg  [2:0] Funct3;
    wire [3:0] Operation_ref;
    wire [3:0] Operation_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_Operation = 0, errt_Operation = 0;
    reg en_Operation = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
    TopModule top_module1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_Operation && (Operation_ref !== (Operation_ref ^ Operation_dut ^ Operation_ref))) begin
                    if (err_Operation == 0) errt_Operation = $time;
                    err_Operation = err_Operation + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, j;
    reg [6:0] f7 [0:5];
    initial begin
        f7[0] = 7'b0000000; f7[1] = 7'b0100000; f7[2] = 7'b0000001; f7[3] = 7'b1100000; f7[4] = 7'b0100001; f7[5] = 7'b1111111;
        // all ALUOp x Funct3 x Funct7 combinations
        for (i = 0; i < 4096; i = i + 1) begin
            {ALUOp, Funct3, Funct7} = i;
            #5 check(); #5;
        end
        // random order with the interesting Funct7 values
        for (i = 0; i < 2000; i = i + 1) begin
            ALUOp = $random; Funct3 = $random;
            if ($random & 1) Funct7 = f7[{$random} % 6]; else Funct7 = $random;
            #5 check(); #5;
        end
        $finish;
    end


    final begin
        if (err_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", err_Operation, errt_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
