// Testbench for self_contain__Prob014_sequence_generator
module tb;
    // clock: period 100, posedge at 50+100k
    reg clk = 0;
    always #50 clk = ~clk;

    reg  rst_n;
    wire data_ref, data_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data_dut));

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
            if (differs(1, data_ref, data_dut, {256{1'b1}})) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t in: rst_n=%h | data ref=%h dut=%h", $time, rst_n, data_ref, data_dut);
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
            #30; rst_n = 0;
            #hold; rst_n = 1;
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

    integer k, j;


    initial begin
        rst_n = 1;
        #5 rst_n = 0;
        #185 rst_n = 1;
        repeat (40) tick;
        // reset at every phase of the 6-cycle pattern, with different release styles
        for (k = 0; k < 24; k = k + 1) begin
            repeat (k % 12 + 2) tick;
            arst(pick_hold(k));
            repeat (3 + (k % 9)) tick;
        end
        // back-to-back resets
        tick; arst(40); tick; arst(155); tick; arst(20); repeat (14) tick;
        // random resets
        for (k = 0; k < 1500; k = k + 1) begin
            tick;
            if ($urandom_range(0, 99) < 4) arst(pick_hold($urandom));
        end
        repeat (30) tick;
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
