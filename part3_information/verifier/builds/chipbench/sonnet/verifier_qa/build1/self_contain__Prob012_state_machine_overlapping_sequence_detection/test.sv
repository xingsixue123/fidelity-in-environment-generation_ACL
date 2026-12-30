// Testbench for self_contain__Prob012_state_machine_overlapping_sequence_detection
module tb;
    // clock: period 100, posedge at 50+100k
    reg clk = 0;
    always #50 clk = ~clk;

    reg  rst;
    reg  data;
    wire flag_ref, flag_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    integer errors  = 0;
    integer samples = 0;

    // bit i is compared when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
    function automatic bit differs(input integer n, input [255:0] r, input [255:0] d, input [255:0] c);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < n; i = i + 1)
                if (c[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        reg bad;
        begin
            samples = samples + 1;
            bad = 0;
            if (differs(1, flag_ref, flag_dut, {256{1'b1}})) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t in: rst=%h data=%h | flag ref=%h dut=%h", $time, rst, data, flag_ref, flag_dut);
                end
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): 20 after posedge, 20 after negedge, 10 before posedge.
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // advance to the next clock edge + 10: synchronous inputs change here
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    // asynchronous reset pulse: call right after tick (posedge+10); asserts at posedge+40, releases `hold` later
    task automatic arst(input integer hold);
        begin
            #30; rst = 0;
            #hold; rst = 1;
        end
    endtask
    function automatic integer pick_hold(input integer r);
        // release lands at posedge+60, +80, +95, +95 (next cycle), +35 (next cycle), +95 (two cycles later)
        case (r % 6)
            0: pick_hold = 20;
            1: pick_hold = 40;
            2: pick_hold = 55;
            3: pick_hold = 155;
            4: pick_hold = 195;
            default: pick_hold = 255;
        endcase
    endfunction

    task automatic send(input [31:0] bits, input integer n);
        integer j;
        begin
            for (j = n - 1; j >= 0; j = j - 1) begin
                tick; data = bits[j];
            end
        end
    endtask
    integer k, r, pat_left;
    reg [3:0] pat;


    initial begin
        rst = 1; data = 0; pat_left = 0; pat = 4'b1011;
        #5 rst = 0;            // falling edge of rst at t=5 (before the first clock edge)
        #185 rst = 1;          // released between clock edges (t=190)
        send(8'b00000000, 5);
        // directed sequences
        send(4'b1011, 4); send(0, 4);
        send(8'b10110111, 8); send(0, 4);
        send(7'b1011011, 7); send(0, 3);
        send(6'b101011, 6); send(0, 3);
        send(8'b10101011, 8); send(0, 3);
        send(6'b111011, 6); send(0, 3);
        send(12'b101101011011, 12); send(0, 3);
        send(16'b1011_1011_1011_0110, 16); send(0, 3);
        send(8'b10100101, 8); send(0, 3);
        send(8'b11111111, 8); send(0, 4);
        send(8'b10111011, 8); send(0, 4);
        send(8'b10010110, 8); send(0, 4);
        send(8'b01101101, 8); send(0, 4);
        // reset while flag is high (async: must clear at once), several release styles
        for (k = 0; k < 6; k = k + 1) begin
            send(4'b1011, 4);
            tick; tick;            // flag = 1 now
            arst(pick_hold(k));
            send(0, 6);
        end
        // reset one cycle earlier (state S4 about to raise flag) and in the middle of a pattern
        for (k = 0; k < 6; k = k + 1) begin
            send(4'b1011, 4);
            tick;                  // state S4, flag still 0
            arst(pick_hold(k + 2));
            send(4'b1011, 4); send(0, 4);
            send(3'b101, 3);
            tick; arst(pick_hold(k));     // reset after 101, then 1: no match
            send(4'b1, 1); send(0, 5);
        end
        // random stream with embedded patterns and random asynchronous resets
        for (k = 0; k < 4000; k = k + 1) begin
            tick;
            if (pat_left == 0 && $urandom_range(0, 99) < 12) pat_left = 4;
            if (pat_left > 0) begin data = pat[pat_left - 1]; pat_left = pat_left - 1; end
            else data = $urandom;
            if ($urandom_range(0, 99) < 3) arst(pick_hold($urandom));
        end
        send(0, 6);
        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
