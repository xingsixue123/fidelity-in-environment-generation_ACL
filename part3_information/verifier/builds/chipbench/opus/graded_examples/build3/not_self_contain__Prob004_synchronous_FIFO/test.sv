`timescale 1 ps/1 ps
`default_nettype wire

// Provided module (verbatim from the prompt); the design under test instantiates it.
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

module tb_stim (
    input              clk,
    output logic       rst_n,
    output logic       winc,
    output logic       rinc,
    output logic [7:0] wdata
);
    localparam int DEPTH = 16;   // default parameters of TopModule (not overridden)

    // one clock cycle: inputs (incl. the reset) change right at the rising edge (nonblocking)
    task automatic step(input logic w, input logic r, input logic rn = 1'b1);
        @(posedge clk);
        winc  <= w;
        rinc  <= r;
        rst_n <= rn;
        wdata <= 8'($urandom);
    endtask
    task automatic rnd(input int n, input int pw, input int pr);
        repeat (n) step($urandom_range(0, 99) < pw, $urandom_range(0, 99) < pr);
    endtask
    // reset held low for `hold` rising edges, random traffic requests meanwhile
    task automatic reset_pulse(input int hold);
        repeat (hold) step($urandom_range(0, 1), $urandom_range(0, 1), 1'b0);
    endtask

    initial begin
        rst_n = 1'b1; winc = 1'b0; rinc = 1'b0; wdata = 8'h00;   // power-up: undefined until reset
        reset_pulse(3);
        repeat (3) step(0, 0);
        // fill to full, keep writing while full
        repeat (DEPTH + 4) step(1, 0);
        // full: simultaneous write+read (write must be ignored while full), refill, repeat
        repeat (5) begin step(1, 1); step(1, 0); end
        repeat (3) step(0, 0);
        // drain to empty, keep reading while empty
        repeat (DEPTH + 4) step(0, 1);
        // empty: simultaneous write+read (read must be ignored while empty)
        repeat (5) begin step(1, 1); step(0, 1); end
        repeat (3) step(0, 0);
        // single-entry operations and long idle
        step(1, 0); repeat (4) step(0, 0); step(0, 1); repeat (4) step(0, 0);
        step(1, 0); step(0, 1); step(1, 0); step(0, 1); step(1, 1); step(1, 1); step(0, 1); step(0, 1);
        repeat (8) step(0, 0);
        // occupancy around DEPTH-1 / DEPTH
        repeat (DEPTH - 1) step(1, 0);
        repeat (4) step(1, 1);
        step(1, 0); step(1, 1); step(0, 1); step(1, 0); step(1, 0); step(0, 1); step(0, 1);
        // occupancy around 1 / 0
        repeat (DEPTH + 2) step(0, 1);
        step(1, 0); repeat (4) step(1, 1); step(0, 1); step(1, 1); step(1, 0); step(0, 1); step(0, 1);
        // reset while full / partially filled / empty, then traffic
        repeat (DEPTH + 2) step(1, 0);
        reset_pulse(1);
        repeat (6) step(0, 1);
        rnd(40, 70, 30);
        reset_pulse(2);
        rnd(40, 50, 50);
        repeat (DEPTH + 2) step(0, 1);
        reset_pulse(3);
        repeat (DEPTH + 4) step(1, 0);
        repeat (DEPTH + 4) step(0, 1);
        // back-to-back reset pulses
        rnd(10, 80, 20); reset_pulse(1); rnd(3, 80, 20); reset_pulse(1); rnd(10, 60, 40);
        // random traffic with different balances (many pointer wrap-arounds)
        rnd(600, 50, 50);
        rnd(300, 85, 30);
        rnd(300, 30, 85);
        rnd(150, 100, 100);
        rnd(300, 90, 90);
        rnd(200, 10, 10);
        rnd(300, 60, 45);
        // random traffic with random resets
        repeat (1500) begin
            if ($urandom_range(0, 99) == 0) reset_pulse($urandom_range(1, 3));
            else step($urandom_range(0, 99) < 55, $urandom_range(0, 99) < 50);
        end
        repeat (DEPTH + 4) step(0, 1);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_wfull = 0, errortime_wfull = 0;
    int errors_rempty = 0, errortime_rempty = 0;
    int errors_rdata = 0, errortime_rdata = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // rising edges at 5, 15, 25, ...

    logic       rst_n, winc, rinc;
    logic [7:0] wdata;
    logic       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    logic [7:0] rdata_ref, rdata_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata));

    RefModule good1 (
        .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule top_module1 (
        .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    // The prompt does not say whether rst_n is synchronous or asynchronous: between the
    // assertion of rst_n and the first rising edge that samples it low, outputs are don't-care.
    logic rst_sampled = 1'b1;
    always @(posedge clk) rst_sampled <= rst_n;
    wire  rst_dc = (rst_n === 1'b0) && (rst_sampled !== 1'b0);

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (!rst_dc) begin
                if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
                    if (errors_wfull == 0) errortime_wfull = $time;
                    errors_wfull++;
                end
                if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
                    if (errors_rempty == 0) errortime_rempty = $time;
                    errors_rempty++;
                end
                if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
                    if (errors_rdata == 0) errortime_rdata = $time;
                    errors_rdata++;
                end
                if ({wfull_ref, rempty_ref, rdata_ref} !==
                    ({wfull_ref, rempty_ref, rdata_ref} ^ {wfull_dut, rempty_dut, rdata_dut} ^ {wfull_ref, rempty_ref, rdata_ref})) begin
                    if (errors == 0) errortime = $time;
                    errors++;
                end
            end
            #5;
        end
    end

    final begin
        if (errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errors_wfull, errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errors_rempty, errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errors_rdata, errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
