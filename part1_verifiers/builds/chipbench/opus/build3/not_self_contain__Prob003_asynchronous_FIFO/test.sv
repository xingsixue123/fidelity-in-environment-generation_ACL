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

    // two unrelated clocks; wclk edges at multiples of 10, rclk edges at 5 (mod 10): never simultaneous
    reg wclk = 1'b0, rclk = 1'b0;
    int hw = 50, hr = 50;    // half periods (multiples of 10)
    initial begin #10; forever begin wclk = ~wclk; #(hw); end end
    initial begin #15; forever begin rclk = ~rclk; #(hr); end end
    reg clk = 1'b0;          // unused helper (kept for uniformity)

    logic wrstn;
    logic rrstn;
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

    localparam int NPH = 18;
    int cur_ph = -1, pw = 0, pr = 0;
    bit in_reset = 0;

    RefModule good1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref) );

    TopModule top_module1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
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
        wrstn = 0; rrstn = 0; winc = 0; rinc = 0; wdata = 0;
        check_en = 1'b1;
        #300;
        @(posedge wclk) #2 wrstn = 1;
        @(posedge rclk) #2 rrstn = 1;
        #200;
        fork
            // ---------------- write side
            begin
                for (int ph = 0; ph < NPH; ph++) begin
                    wait (cur_ph == ph);
                    while (cur_ph == ph) begin
                        @(posedge wclk) #2;
                        if (in_reset) begin winc = 0; end
                        else begin
                            winc  = ($urandom_range(0, 99) < pw);
                            wdata = $urandom;
                        end
                    end
                end
                winc = 0;
            end
            // ---------------- read side
            begin
                for (int ph = 0; ph < NPH; ph++) begin
                    wait (cur_ph == ph);
                    while (cur_ph == ph) begin
                        @(posedge rclk) #2;
                        if (in_reset) rinc = 0;
                        else rinc = ($urandom_range(0, 99) < pr);
                    end
                end
                rinc = 0;
            end
            // ---------------- phase control
            begin
                for (int ph = 0; ph < NPH; ph++) begin
                    case (ph % 9)
                        0: begin hw = 50;  hr = 50;  pw = 100; pr = 0;   end   // fill / write while full
                        1: begin hw = 50;  hr = 50;  pw = 0;   pr = 100; end   // drain / read while empty
                        2: begin hw = 30;  hr = 110; pw = 90;  pr = 60;  end   // fast writer
                        3: begin hw = 110; hr = 30;  pw = 60;  pr = 90;  end   // fast reader
                        4: begin hw = 70;  hr = 50;  pw = 50;  pr = 50;  end
                        5: begin hw = 40;  hr = 60;  pw = 100; pr = 100; end
                        6: begin hw = 60;  hr = 40;  pw = 70;  pr = 30;  end
                        7: begin hw = 20;  hr = 70;  pw = 30;  pr = 100; end
                        default: begin hw = 90; hr = 30; pw = 100; pr = 40; end
                    endcase
                    cur_ph = ph;
                    #(14000);
                    if (ph == 6 || ph == 13) begin
                        // reset both domains while the FIFO holds data
                        in_reset = 1;
                        #(300);
                        @(posedge wclk) #7 wrstn = 0;
                        @(posedge rclk) #2 rrstn = 0;
                        #(600);
                        @(posedge rclk) #7 rrstn = 1;
                        @(posedge wclk) #2 wrstn = 1;
                        #(400);
                        in_reset = 0;
                    end
                end
                cur_ph = NPH;
            end
        join
        #500;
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
        #5000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
