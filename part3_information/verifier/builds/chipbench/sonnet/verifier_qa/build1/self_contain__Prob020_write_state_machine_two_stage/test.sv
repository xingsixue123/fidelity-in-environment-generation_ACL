// Testbench for self_contain__Prob020_write_state_machine_two_stage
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
    integer k, p1;


    initial begin
        rst = 1; data = 0;
        #5 rst = 0;
        #185 rst = 1;
        send(0, 4);
        // directed walks through S0..S4
        send(5'b11111, 5); send(0, 3);
        send(12'b1_0_1_0_1_0_1_0_1_0_1_0, 12); send(0, 3);
        send(16'b0000_1111_0000_1111, 16);
        send(8'b11110000, 8);
        send(8'b11101111, 8);
        send(10'b1111111111, 10);
        send(10'b1011101110, 10);
        send(16'b1100110011001111, 16);
        send(0, 4);
        // reset while in S4 (flag high, combinational: must drop at once) and in S1..S3
        for (k = 0; k < 6; k = k + 1) begin
            send(4'b1111, 4);
            tick;
            arst(pick_hold(k));
            send(4'b0111, 4);
            tick; arst(pick_hold(k + 3));
            send(5'b11011, 5); send(0, 2);
        end
        // random streams with different densities of ones, random asynchronous resets
        for (k = 0; k < 5000; k = k + 1) begin
            tick;
            if (k % 1000 == 0) p1 = 50;
            else if (k % 1000 == 200) p1 = 70;
            else if (k % 1000 == 400) p1 = 30;
            else if (k % 1000 == 600) p1 = 85;
            else if (k % 1000 == 800) p1 = 15;
            data = ($urandom_range(0, 99) < p1);
            if ($urandom_range(0, 99) < 2) arst(pick_hold($urandom));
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
