`timescale 1 ps/1 ps

// 8.7x fractional divider: 3 periods of 8 then 7 periods of 9 input cycles,
// repeating every 87 input cycles; clk_out high for the first 4 input cycles of
// each period (registered, first rising on the first clk_in posedge after rst
// goes high). clk_in period 10 (posedges at 5,15,...); clk_out compared twice per
// cycle (3 time units after each edge).
// rst is active low (not specified asynchronous): it is asserted/released right
// after posedges (1 time unit later), samples are skipped while rst is low until
// a posedge occurred inside the reset.
module tb();

    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    wire  out_ref, out_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk_in(clk_in), .rst(rst), .clk_out(out_ref));
    TopModule top_module1 (.clk_in(clk_in), .rst(rst), .clk_out(out_dut));

    bit rst_settled = 0;
    always @(posedge clk_in) rst_settled <= !rst;

    task automatic sample;
        if (rst || rst_settled) begin
            samples++;
            if (out_ref !== (out_ref ^ out_dut ^ out_ref)) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
        end
    endtask
    always @(posedge clk_in) #3 sample();
    always @(negedge clk_in) #3 sample();

    task automatic do_reset(input int cycles);
        @(posedge clk_in); #1 rst = 0;
        repeat (cycles) @(posedge clk_in);
        #1 rst = 1;
    endtask

    initial begin
        rst = 0;
        repeat (3) @(posedge clk_in);
        #1 rst = 1;
        repeat (87 * 6) @(posedge clk_in);
        // resets at various points of the 87-cycle super period
        for (int k = 0; k < 10; k++) begin
            repeat (7 + k * 9) @(posedge clk_in);
            do_reset(1 + k % 3);
            repeat (100) @(posedge clk_in);
        end
        repeat (87 * 4) @(posedge clk_in);
        repeat (10) begin
            repeat ($urandom_range(1, 200)) @(posedge clk_in);
            do_reset($urandom_range(1, 4));
        end
        repeat (87 * 3) @(posedge clk_in);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
