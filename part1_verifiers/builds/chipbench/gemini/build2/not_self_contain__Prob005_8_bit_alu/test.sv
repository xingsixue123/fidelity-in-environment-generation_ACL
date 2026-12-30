`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;

    wire [7:0] out_c_ref;
    wire [7:0] out_c_dut;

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

    reg [7:0] CORNERS [0:7];
    integer op_i, a_i, b_i, seed;

    initial begin
        CORNERS[0] = 8'h00; CORNERS[1] = 8'h01; CORNERS[2] = 8'h55; CORNERS[3] = 8'h7F;
        CORNERS[4] = 8'h80; CORNERS[5] = 8'hAA; CORNERS[6] = 8'hFE; CORNERS[7] = 8'hFF;
        seed = 32'h0505_9876;

        in_A = 8'h00; in_B = 8'h00; in_operation = 2'b00;

        // Exhaustive corner pairs across all 4 operations
        for (op_i = 0; op_i < 4; op_i = op_i + 1) begin
            for (a_i = 0; a_i < 8; a_i = a_i + 1) begin
                for (b_i = 0; b_i < 8; b_i = b_i + 1) begin
                    @(posedge clk);
                    in_operation <= op_i[1:0];
                    in_A         <= CORNERS[a_i];
                    in_B         <= CORNERS[b_i];
                end
            end
        end

        // Random stress across all 4 operations
        repeat (800) begin
            @(posedge clk);
            in_operation <= $random(seed);
            in_A         <= $random(seed);
            in_B         <= $random(seed);
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
