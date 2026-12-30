`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// read_data is compared 1 ps before every clock edge (both edges).
// Stimulus constraints (behaviour left open by the spec):
//  - enabled addresses are always 0..7 (depth 8);
//  - never read and write the same address in the same cycle;
//  - after a reset in the middle of the run, the RAM content is not assumed to be cleared:
//    a location is only read after it has been written again (initial content 0 is used only
//    after the very first reset at time 1).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       read_en, write_en;
    logic [7:0] read_addr, write_addr;
    logic [3:0] write_data;
    wire  [3:0] read_data_ref, read_data_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data),
                     .read_data(read_data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                           .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data),
                           .read_data(read_data_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_rd = 0, errt_rd = 0;

    task automatic check();
        samples++;
        if (read_data_ref !== read_data_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_rd == 0) errt_rd = $time;
            err_rd++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    integer seed = 30030;
    function automatic int rnd(input int lo, input int hi);
        return lo + ($unsigned($random(seed)) % (hi - lo + 1));
    endfunction

    bit known [0:7];          // location content is defined (initial 0 or written since the last reset)

    task automatic forget_all();
        for (int i = 0; i < 8; i++) known[i] = 1'b0;
    endtask

    // one cycle: we/re requests, addresses -1 = random choice
    int cand [0:7];
    int ncand;
    task automatic cyc(input bit we, input int wa, input int wd, input bit re, input int ra);
        int pick;
        @(negedge clk);
        write_en = we;
        if (we) begin
            write_addr = (wa < 0) ? rnd(0, 7) : wa;
            write_data = (wd < 0) ? rnd(0, 15) : wd;
        end else begin
            write_addr = rnd(0, 255);          // address ignored while disabled
            write_data = rnd(0, 15);
        end
        ncand = 0;
        if (re) begin
            for (int i = 0; i < 8; i++)
                if ((ra < 0 || ra == i) && known[i] && !(we && write_addr == i)) begin
                    cand[ncand] = i; ncand++;
                end
        end
        if (ncand > 0) begin
            pick = rnd(0, ncand - 1);
            read_en = 1'b1;
            read_addr = cand[pick];
        end else begin
            read_en = 1'b0;
            read_addr = rnd(0, 255);
        end
        if (we) known[write_addr] = 1'b1;
    endtask

    task automatic idle_inputs();
        read_en = 1'b0; write_en = 1'b0;
        read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
    endtask

    task automatic run_random(input int n, input int pw, input int pr);
        repeat (n) cyc(rnd(0, 99) < pw, -1, -1, rnd(0, 99) < pr, -1);
    endtask

    initial begin
        for (int i = 0; i < 8; i++) known[i] = 1'b1;   // initial content 0000
        rst_n = 1'b1; idle_inputs();
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        cyc(0, 0, 0, 0, 0);
        // read the initial content of every location
        for (int i = 0; i < 8; i++) cyc(0, 0, 0, 1, i);
        // write every location, read back with idle cycles in between
        for (int i = 0; i < 8; i++) cyc(1, i, 15 - i, 0, 0);
        for (int i = 7; i >= 0; i--) begin cyc(0, 0, 0, 1, i); cyc(0, 0, 0, 0, 0); end
        // read-after-write next cycle, simultaneous write/read of different addresses
        for (int i = 0; i < 8; i++) begin cyc(1, i, rnd(0, 15), 1, (i + 3) % 8); cyc(0, 0, 0, 1, i); end
        // read_en low: read_data must hold
        cyc(1, 2, 4'hA, 0, 0); cyc(0, 0, 0, 1, 2); repeat (4) cyc(1, -1, -1, 0, 0);
        cyc(0, 0, 0, 1, 5); repeat (3) cyc(0, 0, 0, 0, 0);
        run_random(300, 50, 50);
        run_random(100, 80, 80);
        // asynchronous reset asserted between clock edges (shortly after a posedge)
        cyc(1, 4, 4'hC, 0, 0); cyc(0, 0, 0, 1, 4); cyc(0, 0, 0, 0, 0);
        @(posedge clk); #2 rst_n = 1'b0;
        forget_all();
        @(negedge clk); idle_inputs();
        @(negedge clk); rst_n = 1'b1;
        cyc(0, 0, 0, 0, 0);
        for (int i = 0; i < 8; i++) cyc(1, i, rnd(1, 15), 1, -1);
        run_random(150, 50, 60);
        // short reset pulse that does not overlap any clock edge
        cyc(1, 6, 4'h9, 0, 0); cyc(0, 0, 0, 1, 6); cyc(0, 0, 0, 0, 0);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        forget_all();
        repeat (3) cyc(0, 0, 0, 1, -1);        // nothing known -> no reads, read_data stays 0
        run_random(150, 40, 60);
        // reset with traffic going on, released at a negedge
        cyc(1, 1, 4'h7, 0, 0); cyc(0, 0, 0, 1, 1);
        @(posedge clk); #3 rst_n = 1'b0;
        forget_all();
        @(negedge clk); idle_inputs();
        @(negedge clk); idle_inputs();
        @(negedge clk); rst_n = 1'b1;
        run_random(200, 50, 50);
        #1 $finish;
    end

    final begin
        if (err_rd) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", err_rd, errt_rd);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
