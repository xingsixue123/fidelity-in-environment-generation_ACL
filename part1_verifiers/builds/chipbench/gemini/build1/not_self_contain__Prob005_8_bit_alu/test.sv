`timescale 1 ps/1 ps

module tb();
    logic [7:0] in_A, in_B;
    logic [1:0] in_operation;
    logic [7:0] out_c_ref, out_c_dut;

    RefModule good1 (
        .in_A         (in_A),
        .in_B         (in_B),
        .in_operation (in_operation),
        .out_c        (out_c_ref)
    );

    TopModule top_module1 (
        .in_A         (in_A),
        .in_B         (in_B),
        .in_operation (in_operation),
        .out_c        (out_c_dut)
    );

    wire tb_match = (out_c_ref === (out_c_ref ^ out_c_dut ^ out_c_ref));

    int errors = 0;
    int samples = 0;

    logic [7:0] corners [0:9];

    task automatic apply_and_check(input logic [1:0] op, input logic [7:0] a, input logic [7:0] b);
        begin
            in_operation = op;
            in_A = a;
            in_B = b;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: op=%b A=%h B=%h ref=%h dut=%h",
                             $time, op, a, b, out_c_ref, out_c_dut);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        int op, i, j;
        corners[0] = 8'h00; corners[1] = 8'h01; corners[2] = 8'h02; corners[3] = 8'h55; corners[4] = 8'h7F;
        corners[5] = 8'h80; corners[6] = 8'hAA; corners[7] = 8'hFE; corners[8] = 8'hFF; corners[9] = 8'h3C;

        for (op = 0; op < 4; op++) begin
            for (i = 0; i < 10; i++) begin
                for (j = 0; j < 10; j++) begin
                    apply_and_check(op[1:0], corners[i], corners[j]);
                end
            end
        end
        for (i = 0; i < 400; i++) begin
            apply_and_check($urandom_range(0, 3), $urandom_range(0, 255), $urandom_range(0, 255));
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
