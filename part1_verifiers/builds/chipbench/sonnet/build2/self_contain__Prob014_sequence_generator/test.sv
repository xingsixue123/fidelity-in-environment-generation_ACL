module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedge at 5, 15, ...

    reg  rst_n;
    wire data_ref, data_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data_dut));

    integer errors = 0, samples = 0, shown = 0;
    integer cycles = 0;

    task automatic cmp;
        begin
            samples = samples + 1;
            if (data_ref !== data_dut) begin
                errors = errors + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst_n=%b : ref data=%b dut data=%b", $time, rst_n, data_ref, data_dut);
                end
            end
        end
    endtask

    // One clock cycle, called at P+3. The reset input takes value rs at P+3 and value rm at P+6 (i.e. both
    // asynchronous to the clock; pulses that miss every edge are possible). Samples: P+4, P+7, P+8, next P+2.
    task automatic cyc(input rs, input rm);
        begin
            rst_n = rs;
            #2; cmp;                 // P+5 (>= 2 units after the reset event: tolerates `<= #1` register delays)
            #1; rst_n = rm;          // P+6
            #2; cmp;                 // P+8
            @(posedge clk); #2;      // P+2 of the next cycle
            cmp;
            #1;                      // P+3
            cycles = cycles + 1;
        end
    endtask

    task automatic run(input integer n);        // n cycles without reset
        integer k;
        begin for (k = 0; k < n; k = k + 1) cyc(1, 1); end
    endtask

    integer i, j, m;
    reg [31:0] r;
    initial begin
        rst_n = 1;
        #1 rst_n = 0;                 // real falling edge at t=1 (asynchronous reset)
        #2; cmp;                      // t=3: data must be 0 while rst_n is low
        @(posedge clk); #2; cmp;      // t=7
        #1;                           // P+3
        cyc(0, 0); cyc(0, 0);
        cyc(0, 1);                    // release in the middle of a cycle
        run(20);
        // reset exactly at every phase of the 6-cycle pattern, three flavours each
        for (i = 0; i < 6; i = i + 1) begin
            for (m = 0; m < 3; m = m + 1) begin
                run(12 + i);
                case (m)
                    0: begin cyc(0, 1); end                 // glitch pulse inside one cycle (no clock edge inside)
                    1: begin cyc(0, 0); cyc(0, 1); end      // held across one edge, released mid-cycle
                    2: begin cyc(1, 0); cyc(0, 0); cyc(1, 1); end  // asserted late, held two edges, released at P+3
                endcase
            end
        end
        // random resets
        for (i = 0; i < 6000; i = i + 1) begin
            r = $urandom;
            if (r[5:0] < 12) begin
                case (r[7:6])
                    0: cyc(0, 1);
                    1: begin cyc(0, 0); cyc(0, 1); end
                    2: begin cyc(1, 0); cyc(1, 1); end      // asserted at P+6, released at next P+3 (spans an edge)
                    3: begin cyc(0, 0); cyc(0, 0); cyc(1, 1); end
                endcase
            end else run(1 + r[10:8]);
        end
        run(30);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
