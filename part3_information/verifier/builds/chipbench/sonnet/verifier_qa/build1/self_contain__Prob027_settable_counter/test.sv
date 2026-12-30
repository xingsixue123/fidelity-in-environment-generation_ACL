// Testbench for the settable hexadecimal counter (number lags the internal count by one cycle; async active-low reset)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    reg        set;
    reg  [3:0] set_num;
    wire [3:0] num_ref, num_dut;
    wire       zero_ref, zero_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(num_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(num_dut));

    localparam W = 5;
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
            if (differs({num_ref, zero_ref}, {num_dut, zero_dut}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b set=%b set_num=%0d number ref=%0d dut=%0d zero ref=%b dut=%b",
                             $time, rst_n, set, set_num, num_ref, num_dut, zero_ref, zero_dut);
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

    integer k, n, run, pset;
    initial begin
        rst_n = 1; set = 0; set_num = 0;
        #5 rst_n = 0;
        set = 1; set_num = 4'd9;            // set has no effect while reset is active
        repeat (3) cyc;
        set = 0;
        rst_off;
        repeat (40) cyc;                    // free running through the wrap
        // single sets of every value
        for (k = 0; k < 16; k = k + 1) begin
            set = 1; set_num = k; cyc;
            set = 0; repeat (2 + (k % 3)) cyc;
        end
        // set held for several cycles, set with value 0, back-to-back sets
        set = 1; set_num = 4'd5; repeat (4) cyc;
        set_num = 4'd0; repeat (3) cyc;
        set_num = 4'd0; cyc; set_num = 4'd15; cyc; set_num = 4'd0; cyc; set_num = 4'd1; cyc;
        set = 0; repeat (20) cyc;
        // set value equal to the value the counter would take next (no visible change) and one before
        for (k = 0; k < 20; k = k + 1) begin
            set = 1; set_num = k; cyc; set = 0; cyc;
        end
        // asynchronous reset mid-run, at all phases, also while set is active
        for (k = 0; k < 24; k = k + 1) begin
            set = (k % 5 == 4); set_num = $urandom;
            for (n = 0; n < 1 + (k % 13); n = n + 1) cyc;
            set = 0;
            rst_on;
            set = (k % 3 == 0); set_num = $urandom;
            case (k % 4)
                0: begin #20 rst_n = 1; end
                1: begin cyc; rst_off; end
                2: begin cyc; cyc; cyc; rst_off; end
                3: begin cyc; #20 rst_n = 1; end
            endcase
            set = 0;
            repeat (3) cyc;
        end
        // random traffic with different set densities
        for (run = 0; run < 8; run = run + 1) begin
            pset = (run % 4 == 0) ? 2 : (run % 4 == 1) ? 6 : (run % 4 == 2) ? 16 : 3;
            for (k = 0; k < 120; k = k + 1) begin
                set     = ($urandom % pset) == 0;
                set_num = ($urandom % 4 == 0) ? 4'd0 : $urandom;
                cyc;
                if ($urandom % 70 == 0) begin
                    rst_on; repeat ($urandom % 3) cyc; rst_off; cyc;
                end
            end
        end
        set = 0;
        repeat (20) cyc;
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
