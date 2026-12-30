`timescale 1 ps/1 ps

module tb();
    logic [7:0]  A;
    logic [15:0] B_ref, B_dut;

    RefModule good1 (
        .A (A),
        .B (B_ref)
    );

    TopModule top_module1 (
        .A (A),
        .B (B_dut)
    );

    wire tb_match = (B_ref === (B_ref ^ B_dut ^ B_ref));

    int errors = 0;
    int samples = 0;

    initial begin
        int v;
        // Exhaustively test all 256 values of 8-bit input A
        for (v = 0; v < 256; v++) begin
            A = v[7:0];
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: A=%0d(%h) ref=%0d(%h) dut=%0d(%h)",
                             $time, A, A, B_ref, B_ref, B_dut, B_dut);
                errors++;
            end
            #5;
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
