`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [7:0] in_A,
    output logic [7:0] in_B,
    output logic [1:0] in_operation
);
    initial begin

        in_A <= 0; in_B <= 0; in_operation <= 0;
        for (int op = 0; op < 4; op++)
            for (int i = 0; i < 16; i++)
                for (int j = 0; j < 16; j++) begin
                    @(posedge clk);
                    in_operation <= op[1:0];
                    in_A <= {i[3:0], i[3:0] ^ 4'h5};
                    in_B <= {j[3:0] ^ 4'hA, j[3:0]};
                end
        repeat (2000) begin
            @(posedge clk);
            in_A <= $urandom; in_B <= $urandom; in_operation <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_out_c;
        int errortime_out_c;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    logic [7:0] out_c_ref;
    logic [7:0] out_c_dut;

    wire match_out_c = (out_c_ref === (out_c_ref ^ out_c_dut ^ out_c_ref));
    wire tb_match = match_out_c;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .in_A,
        .in_B,
        .in_operation );

    RefModule good1 (
        .in_A,
        .in_B,
        .in_operation,
        .out_c(out_c_ref) );

    TopModule top_module1 (
        .in_A,
        .in_B,
        .in_operation,
        .out_c(out_c_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_out_c) begin
            if (stats1.errors_out_c == 0) stats1.errortime_out_c = $time;
            stats1.errors_out_c = stats1.errors_out_c + 1'b1;
        end
    end

    final begin
        if (stats1.errors_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", stats1.errors_out_c, stats1.errortime_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
