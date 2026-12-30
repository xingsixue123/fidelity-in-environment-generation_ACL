`timescale 1 ps/1 ps

module tb();
    // clk_fast: period 10 (edges at 5,10,15,20...)
    // clk_slow: period 100 (10x slower, shifted by #2 -> edges at 52,102,152,202...) -> never coincide!
    logic clk_fast = 0;
    logic clk_slow = 0;
    logic rst_n, data_in;
    logic data_out_ref, data_out_dut;

    always #5 clk_fast = ~clk_fast;

    initial begin
        #2;
        forever #50 clk_slow = ~clk_slow;
    end

    RefModule good1 (
        .clk_fast (clk_fast),
        .clk_slow (clk_slow),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .data_out (data_out_ref)
    );

    TopModule top_module1 (
        .clk_fast (clk_fast),
        .clk_slow (clk_slow),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .data_out (data_out_dut)
    );

    wire tb_match = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    // Sample 1ps after each clk_fast posedge (at 6, 16, 26... mod 10; clk_slow edges are at 2 mod 10 -> 4ps margin!)
    always @(posedge clk_fast) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b din=%b ref=%b dut=%b",
                             $time, rst_n, data_in, data_out_ref, data_out_dut);
                errors++;
            end
        end
    end

    task automatic send_pulse(input int width_fast_cycles, input int wait_slow_cycles);
        begin
            data_in <= 1'b1;
            repeat (width_fast_cycles) @(posedge clk_fast);
            data_in <= 1'b0;
            repeat (wait_slow_cycles) @(posedge clk_slow);
        end
    endtask

    initial begin
        rst_n   = 1'b1;
        data_in = 1'b0;
        #1;
        rst_n   = 1'b0;
        #2;
        check_en = 1'b1;

        repeat (2) @(posedge clk_slow);
        @(posedge clk_fast);
        rst_n <= 1'b1;
        repeat (3) @(posedge clk_fast);

        // 1. Single-cycle pulses at multiple phases within clk_slow period
        send_pulse(1, 5);
        repeat (3) @(posedge clk_fast);
        send_pulse(1, 5);
        repeat (6) @(posedge clk_fast);
        send_pulse(1, 5);
        repeat (9) @(posedge clk_fast);
        send_pulse(1, 5);

        // 2. Test level-sampling (not edge-detection): 2-cycle pulse toggles twice -> net 0 pulses!
        repeat (2) @(posedge clk_fast);
        send_pulse(2, 5);

        // 3. Test 3-cycle pulse toggles 3 times -> net 1 pulse!
        repeat (2) @(posedge clk_fast);
        send_pulse(3, 5);

        // 4. Mid-pulse async reset right while data_out == 1 (must clear immediately without waiting for clk_slow!)
        repeat (2) @(posedge clk_fast);
        data_in <= 1'b1;
        @(posedge clk_fast);
        data_in <= 1'b0;
        repeat (2) @(posedge clk_slow); // data_out is now 1!
        repeat (2) @(posedge clk_fast);
        rst_n <= 1'b0; // clears data_out immediately before next clk_slow edge!
        repeat (2) @(posedge clk_slow);
        @(posedge clk_fast);
        rst_n <= 1'b1;

        // 5. Additional single-cycle pulses after reset
        repeat (4) @(posedge clk_fast);
        send_pulse(1, 5);
        repeat (5) @(posedge clk_fast);
        send_pulse(1, 5);

        #2;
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
