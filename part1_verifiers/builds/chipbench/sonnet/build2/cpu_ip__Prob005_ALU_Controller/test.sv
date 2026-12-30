module tb;
    integer errors  = 0;
    integer samples = 0;

    reg  [1:0] ALUOp;
    reg  [6:0] Funct7;
    reg  [2:0] Funct3;
    wire [3:0] r_op, d_op;

    RefModule good1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(r_op));
    TopModule top_module1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(d_op));

    task automatic check;
        begin
            samples = samples + 1;
            if (r_op !== d_op) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ALUOp=%b F7=%b F3=%b ref=%b dut=%b", $time, ALUOp, Funct7, Funct3, r_op, d_op);
            end
        end
    endtask

    task automatic apply(input [1:0] a, input [6:0] f7, input [2:0] f3);
        begin
            ALUOp = a; Funct7 = f7; Funct3 = f3;
            #1 check;
            #3 check;
        end
    endtask

    integer i, seed;
    initial begin
        seed = 32'h77aa55cc;
        ALUOp = 0; Funct7 = 0; Funct3 = 0;
        #1;
        // exhaustive over the whole 12-bit input space (the table is complete)
        for (i = 0; i < 4096; i = i + 1) apply(i[11:10], i[9:3], i[2:0]);
        // reverse order and random order (exposes latch-like behaviour)
        for (i = 4095; i >= 0; i = i - 1) apply(i[11:10], i[9:3], i[2:0]);
        for (i = 0; i < 4000; i = i + 1) apply($random(seed), $random(seed), $random(seed));
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
