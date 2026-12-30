`timescale 1 ps/1 ps

// Provided dual-port RAM (compiled together with the design, as stated in the specification)
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end

endmodule

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    logic wfull_ref;
    logic wfull_dut;
    logic rempty_ref;
    logic rempty_dut;
    logic [7:0] rdata_ref;
    logic [7:0] rdata_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_wfull = 0, errortime_wfull = 0;
    int errors_rempty = 0, errortime_rempty = 0;
    int errors_rdata = 0, errortime_rdata = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((wfull_ref ^ wfull_dut ^ wfull_ref) === wfull_ref)) begin
                if (errors_wfull == 0) errortime_wfull = $time;
                errors_wfull++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output wfull: expected %h, got %h", $time, wfull_ref, wfull_dut);
            end

            if ((1'b1) && !((rempty_ref ^ rempty_dut ^ rempty_ref) === rempty_ref)) begin
                if (errors_rempty == 0) errortime_rempty = $time;
                errors_rempty++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output rempty: expected %h, got %h", $time, rempty_ref, rempty_dut);
            end

            if ((1'b1) && !((rdata_ref ^ rdata_dut ^ rdata_ref) === rdata_ref)) begin
                if (errors_rdata == 0) errortime_rdata = $time;
                errors_rdata++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output rdata: expected %h, got %h", $time, rdata_ref, rdata_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        rst_n = 0; winc = 0; rinc = 0; wdata = 0;
        check_en = 1'b1;
        repeat (3) @(negedge clk);
        rst_n = 1;
        for (int ph = 0; ph < 26; ph++) begin
            int pw, pr, len;
            case (ph % 8)
                0: begin pw = 100; pr = 0;   len = 24;  end   // fill, then write attempts while full
                1: begin pw = 0;   pr = 100; len = 24;  end   // drain, then read attempts while empty
                2: begin pw = 70;  pr = 35;  len = 250; end
                3: begin pw = 35;  pr = 70;  len = 250; end
                4: begin pw = 50;  pr = 50;  len = 250; end
                5: begin pw = 95;  pr = 95;  len = 150; end
                6: begin pw = 80;  pr = 20;  len = 60;  end
                default: begin pw = 20; pr = 80; len = 60; end
            endcase
            for (int i = 0; i < len; i++) begin
                @(negedge clk);
                winc  = ($urandom_range(0, 99) < pw);
                rinc  = ($urandom_range(0, 99) < pr);
                wdata = $urandom;
                // never request in a cycle where the flag is not determined by the specification
                if (wfull_ref  === 1'bx) winc = 1'b0;
                if (rempty_ref === 1'bx) rinc = 1'b0;
                // simultaneous write+read while full: not specified whether the write may be accepted
                if (wfull_ref === 1'b1 && winc && rinc) begin
                    if ($urandom_range(0, 1)) winc = 1'b0; else rinc = 1'b0;
                end
            end
            if (ph == 12 || ph == 21) begin
                // reset while the FIFO holds data
                @(negedge clk);
                winc = 0; rinc = 0;
                rst_n = 0;
                repeat ($urandom_range(1, 3)) @(negedge clk);
                rst_n = 1;
            end
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errors_wfull, errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errors_rempty, errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errors_rdata, errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
