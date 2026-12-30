`timescale 1 ps/1 ps

module stimulus_gen (
    input              clk,
    output logic       rst_n,
    output logic       valid_in,
    output logic [7:0] data_in
);
    int dens;

    // delay after a posedge that avoids the sample instants (+4, +9) and clock edges
    function automatic int tb_dly();
        int d;
        d = $urandom_range(1, 6);
        return (d > 3) ? d + 2 : d;   // 1,2,3,6,7,8
    endfunction

    // n valid inputs, each followed by 'gap' idle cycles (data_in keeps changing)
    task automatic feed(input int n, input int gap);
        for (int i = 0; i < n; i++) begin
            @(posedge clk);
            valid_in <= 1'b1;
            data_in  <= $urandom;
            for (int j = 0; j < gap; j++) begin
                @(posedge clk);
                valid_in <= 1'b0;
                data_in  <= $urandom;
            end
        end
        @(posedge clk);
        valid_in <= 1'b0;
        data_in  <= $urandom;
    endtask

    initial begin
        rst_n <= 1'b0; valid_in <= 1'b0; data_in <= 8'd0;
        // valid_in while reset is held must be ignored
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hFF;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h5A;
        @(posedge clk); rst_n <= 1'b1; valid_in <= 1'b0;

        // Directed: back-to-back inputs with recognisable values
        for (int i = 0; i < 10; i++) begin
            @(posedge clk);
            valid_in <= 1'b1;
            data_in  <= {4'(i), 4'(15 - i)};
        end
        @(posedge clk); valid_in <= 1'b0;
        repeat (3) @(posedge clk);

        // Single input: must wait for the second one before any output
        feed(1, 0);
        repeat (6) @(posedge clk);
        feed(1, 0);           // completes the pair
        repeat (2) @(posedge clk);
        feed(6, 1);
        feed(6, 2);
        feed(5, 4);           // odd count: one byte left pending

        // Async reset with a pending first byte: it must be discarded
        #(3) rst_n = 1'b0;
        #(4) rst_n = 1'b1;    // short pulse, entirely between clock edges
        feed(5, 0);           // pending again
        @(posedge clk); #(2) rst_n = 1'b0;
        @(posedge clk); valid_in <= 1'b1; data_in <= $urandom;   // ignored during reset
        @(posedge clk); valid_in <= 1'b0; #(7) rst_n = 1'b1;
        feed(4, 0);           // pair completed: valid_out is high right now
        #(2) rst_n = 1'b0;    // reset while valid_out high and data_out non-zero
        #(5) rst_n = 1'b1;
        feed(3, 0);
        feed(1, 0);           // valid_out high right now
        #(1) rst_n = 1'b0;
        @(posedge clk); @(posedge clk); rst_n <= 1'b1;
        feed(5, 0);

        // Random section with varying valid density
        for (int blk = 0; blk < 40; blk++) begin
            dens = $urandom_range(0, 3);
            repeat ($urandom_range(20, 80)) begin
                @(posedge clk);
                case (dens)
                    0: valid_in <= 1'b1;
                    1: valid_in <= ($urandom % 4) != 0;
                    2: valid_in <= $urandom % 2;
                    default: valid_in <= ($urandom % 6) == 0;
                endcase
                data_in <= $urandom;
            end
            if (blk == 11 || blk == 23 || blk == 34) begin
                #(tb_dly()) rst_n = 1'b0;
                @(posedge clk); valid_in <= $urandom; data_in <= $urandom;
                #(tb_dly()) rst_n = 1'b1;
            end
        end
        @(posedge clk); valid_in <= 1'b0;
        repeat (3) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_valid_out;
        int errortime_valid_out;
        int errors_data_out;
        int errortime_data_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst_n, valid_in;
    logic [7:0]  data_in;
    logic        valid_out_ref, valid_out_dut;
    logic [15:0] data_out_ref, data_out_dut;

    stimulus_gen stim1 (.clk, .rst_n, .valid_in, .data_in);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                           .valid_out(valid_out_dut), .data_out(data_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { valid_out_ref, data_out_ref } ===
                      ( { valid_out_ref, data_out_ref } ^ { valid_out_dut, data_out_dut } ^ { valid_out_ref, data_out_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref)) begin
            if (stats1.errors_valid_out == 0) stats1.errortime_valid_out = $time;
            stats1.errors_valid_out++;
        end
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
            if (stats1.errors_data_out == 0) stats1.errortime_data_out = $time;
            stats1.errors_data_out++;
        end
        #1;
    end

    final begin
        if (stats1.errors_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", stats1.errors_valid_out, stats1.errortime_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
        if (stats1.errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", stats1.errors_data_out, stats1.errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
