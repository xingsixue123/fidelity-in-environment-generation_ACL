`timescale 1 ps/1 ps

module tb();
    logic [1:0] d0, d1, d2, d3, sel;
    logic [1:0] mux_out_ref, mux_out_dut;

    RefModule good1 (
        .d0      (d0),
        .d1      (d1),
        .d2      (d2),
        .d3      (d3),
        .sel     (sel),
        .mux_out (mux_out_ref)
    );

    TopModule top_module1 (
        .d0      (d0),
        .d1      (d1),
        .d2      (d2),
        .d3      (d3),
        .sel     (sel),
        .mux_out (mux_out_dut)
    );

    wire tb_match = (mux_out_ref === (mux_out_ref ^ mux_out_dut ^ mux_out_ref));

    int errors = 0;
    int samples = 0;

    initial begin
        int v;
        // Exhaustively test all 2^10 = 1024 input combinations
        for (v = 0; v < 1024; v++) begin
            {sel, d3, d2, d1, d0} = v[9:0];
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: sel=%b d={%b,%b,%b,%b} ref=%b dut=%b",
                             $time, sel, d3, d2, d1, d0, mux_out_ref, mux_out_dut);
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
