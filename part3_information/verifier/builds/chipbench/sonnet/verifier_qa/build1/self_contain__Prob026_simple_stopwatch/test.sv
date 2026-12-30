// Testbench for the simple stopwatch (async active-low reset). Runs until the stopwatch freezes at minute=60 and beyond.
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    wire [5:0] sec_ref, sec_dut, min_ref, min_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .second(sec_ref), .minute(min_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .second(sec_dut), .minute(min_dut));

    localparam W = 12;
    integer errors  = 0;
    integer samples = 0;

    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs({min_ref, sec_ref}, {min_dut, sec_dut}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b minute ref=%0d dut=%0d second ref=%0d dut=%0d",
                             $time, rst_n, min_ref, min_dut, sec_ref, sec_dut);
            end
        end
    endtask

    // samples per cycle (posedge at 50+100k): posedge-10, posedge+20, negedge+20
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // inputs change at posedge+10; asynchronous reset events at posedge+40 (call right after cyc)
    task automatic cyc;     begin @(posedge clk); #10; end endtask
    task automatic rst_on;  begin #30 rst_n = 0; end endtask
    task automatic rst_off; begin #30 rst_n = 1; end endtask

    integer k, n;
    initial begin
        rst_n = 1;
        #5 rst_n = 0;
        repeat (3) cyc;
        rst_off;
        repeat (70) cyc;                      // through the first second wrap (second 60 -> 1, minute 1)
        // asynchronous reset at various phases of the first minutes
        for (k = 0; k < 14; k = k + 1) begin
            for (n = 0; n < 7 + 17 * k; n = n + 1) cyc;
            rst_on;
            case (k % 4)
                0: begin #20 rst_n = 1; end
                1: begin cyc; rst_off; end
                2: begin cyc; cyc; rst_off; end
                3: begin cyc; #20 rst_n = 1; end
            endcase
            repeat (3) cyc;
        end
        // reset just around the second 60 -> 1 transition
        repeat (58) cyc; rst_on; #20 rst_n = 1; repeat (59) cyc;       // second ~ 59/60
        rst_on; cyc; rst_off; repeat (62) cyc;                          // reset again around the wrap
        rst_on; #20 rst_n = 1;
        // run to the freeze: 1 + 60*60 edges to minute 60, then stay frozen for a long time
        repeat (3720) cyc;
        repeat (200) cyc;                     // still frozen (minute=60, second=1)
        // reset while frozen, then count again for a while
        rst_on; repeat (2) cyc; rst_off;
        repeat (400) cyc;
        // second full run up to the freeze with a mid-run reset shortly before the freeze
        rst_on; #20 rst_n = 1;
        repeat (3560) cyc;
        rst_on; #20 rst_n = 1;
        repeat (3700) cyc;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
