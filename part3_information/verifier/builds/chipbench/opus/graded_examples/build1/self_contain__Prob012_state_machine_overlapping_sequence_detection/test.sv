`timescale 1 ps/1 ps

module stimulus_gen (
    input        clk,
    output logic rst,
    output logic data
);
    // drive a bit string (MSB first = first bit in time), one bit per clock
    task automatic send(input logic [63:0] bits, input int n);
        for (int i = n - 1; i >= 0; i--) begin
            @(posedge clk);
            data <= bits[i];
        end
    endtask

    int mode;

    initial begin
        rst <= 1'b0; data <= 1'b1;
        @(posedge clk); data <= 1'b0;
        @(posedge clk); data <= 1'b1;
        @(posedge clk); rst <= 1'b1;

        // Directed sequences
        send(64'b10110111, 8);           // example from the prompt: two (overlapping) detections
        send(64'b0000, 4);
        send(64'b1011011011011, 13);     // chained overlaps
        send(64'b0000, 4);
        send(64'b10111011, 8);           // "1011" + "1011" sharing nothing / from ACC on '1'
        send(64'b000, 3);
        send(64'b1010110101011, 13);     // "1010" partial overlaps: 101 -> 0 must keep "10"
        send(64'b0011, 4);
        send(64'b110011011, 9);          // 1 -> 1 stays in "1"
        send(64'b100101100, 9);          // "100" must restart
        send(64'b11111111, 8);
        send(64'b00000000, 8);
        send(64'b1011, 4);
        send(64'b1011, 4);               // back-to-back separate detections
        send(64'b0, 1);

        // Reset while the FSM is in the accept state (pending flag must be suppressed)
        send(64'b1011, 4);
        @(posedge clk); data <= 1'b1; #2 rst = 1'b0;     // mid-cycle assertion after ACC was entered
        @(posedge clk); data <= 1'b0;
        @(posedge clk); data <= 1'b1; #3 rst = 1'b1;     // mid-cycle release
        send(64'b011011, 6);             // "011" after reset must not complete an earlier prefix
        // Reset while flag is high, asserted on a clock edge (NBA)
        send(64'b1011, 4);
        @(posedge clk); data <= 1'b0;
        @(posedge clk); rst <= 1'b0; data <= 1'b1;
        @(posedge clk); data <= 1'b1;
        @(posedge clk); rst <= 1'b1; data <= 1'b1;
        send(64'b011, 3);
        // Reset with partial prefix "101"
        send(64'b0101, 4);
        @(posedge clk); rst <= 1'b0; data <= 1'b1;
        @(posedge clk); data <= 1'b1; #6 rst = 1'b1;
        send(64'b10110, 5);

        // Random: plain random bits, bits biased to 1, and random insertion of the pattern
        for (int blk = 0; blk < 60; blk++) begin
            mode = $urandom_range(0, 3);
            repeat ($urandom_range(10, 40)) begin
                case (mode)
                    0: begin @(posedge clk); data <= $urandom; end
                    1: begin @(posedge clk); data <= ($urandom % 4) != 0; end
                    2: begin
                           if ($urandom % 3 == 0) send(64'b1011, 4);
                           else if ($urandom % 2) send(64'b011, 3);
                           else begin @(posedge clk); data <= $urandom; end
                       end
                    default: begin @(posedge clk); data <= ($urandom % 4) == 0; end
                endcase
            end
            if (blk % 15 == 7) begin
                @(posedge clk); data <= $urandom; #($urandom_range(1, 3)) rst = 1'b0;
                repeat ($urandom_range(1, 3)) begin @(posedge clk); data <= $urandom; end
                #($urandom_range(1, 8)) rst = 1'b1;
            end
        end
        @(posedge clk); data <= 1'b0;
        repeat (3) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_flag;
        int errortime_flag;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    logic flag_ref, flag_dut;

    stimulus_gen stim1 (.clk, .rst, .data);
    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { flag_ref } === ( { flag_ref } ^ { flag_dut } ^ { flag_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin
            if (stats1.errors_flag == 0) stats1.errortime_flag = $time;
            stats1.errors_flag++;
        end
        #1;
    end

    final begin
        if (stats1.errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", stats1.errors_flag, stats1.errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
