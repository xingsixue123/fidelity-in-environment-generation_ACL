// Testbench: synchronous FIFO (WIDTH=8, DEPTH=16). The harness provides dual_port_RAM (candidate must not define it).
//
// Timing per cycle (clk period 10, posedge P at 5,15,...): inputs change at P+3, sample B at P+8, sample A at P'+2.
// Interpretation choices (see DECISIONS.md):
//  * rst_n async/sync is not stated: cycles in which rst_n goes low are not compared before the next edge (sample B masked);
//    reset is always held across at least one clock edge.
//  * rdata is compared only after an accepted read and until the next read attempt (a refused read on empty does not define rdata);
//    it is not compared after reset until the first accepted read.
//  * winc && rinc is never applied while the FIFO is full (write-when-full-with-simultaneous-read is not defined by the prompt).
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

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        winc, rinc;
    reg  [7:0] wdata;
    wire       wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;

    integer errors  = 0;
    integer samples = 0;
    reg     rd_chk  = 0;     // rdata comparable
    integer occ;             // reference occupancy model (for stimulus shaping / coverage)
    integer n_full = 0, n_empty = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

    task cmp(input chk_r);
        reg bad;
        begin
            samples = samples + 1;
            bad = (wfull_r !== wfull_d) || (rempty_r !== rempty_d) || (chk_r && (rdata_r !== rdata_d));
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d rst_n=%b winc=%b rinc=%b wdata=%h : ref full=%b empty=%b rdata=%h | dut full=%b empty=%b rdata=%h (rdchk=%b)",
                             $time, rst_n, winc, rinc, wdata, wfull_r, rempty_r, rdata_r, wfull_d, rempty_d, rdata_d, chk_r);
            end
        end
    endtask

    // One clock cycle: entered at P+3, returns at P'+3.
    task cyc(input r, input w, input rd, input [7:0] d);
        reg rr;
        reg asserting, acc_rd, ref_rd;
        begin
            rr = rd;
            if (r && w && rd && wfull_r) rr = 0;      // never winc&&rinc while full
            asserting = (rst_n === 1'b1) && !r;
            rst_n = r; winc = w; rinc = rr; wdata = d;
            #5;                                       // P+8
            if (!asserting) cmp(rd_chk);
            acc_rd = r && rr && !rempty_r;
            ref_rd = r && rr && rempty_r;
            if (r && w && !wfull_r) occ = occ + 1;
            if (r && rr && !rempty_r) occ = occ - 1;
            if (!r) occ = 0;
            @(posedge clk);
            #2;                                       // P'+2
            if (!r) rd_chk = 0;
            else if (acc_rd) rd_chk = 1;
            else if (ref_rd) rd_chk = 0;
            if (wfull_r === 1'b1) n_full = n_full + 1;
            if (rempty_r === 1'b1) n_empty = n_empty + 1;
            cmp(rd_chk);
            #1;
        end
    endtask

    task wr(input [7:0] d);  begin cyc(1, 1, 0, d); end endtask
    task rdn;                begin cyc(1, 0, 1, $urandom); end endtask
    task idle;               begin cyc(1, 0, 0, $urandom); end endtask
    task wrd(input [7:0] d); begin cyc(1, 1, 1, d); end endtask

    integer i, j, k, seg, pw, pr, lap;
    reg [31:0] rv;
    integer pwt [0:11];
    integer prt [0:11];

    initial begin
        occ = 0;
        pwt[0]=90; prt[0]=10;  pwt[1]=10; prt[1]=90;  pwt[2]=50; prt[2]=50;  pwt[3]=100; prt[3]=100;
        pwt[4]=70; prt[4]=70;  pwt[5]=30; prt[5]=30;  pwt[6]=100; prt[6]=0;   pwt[7]=0;  prt[7]=100;
        pwt[8]=60; prt[8]=40;  pwt[9]=40; prt[9]=60;  pwt[10]=95; prt[10]=95; pwt[11]=5; prt[11]=5;

        rst_n = 1; winc = 0; rinc = 0; wdata = 8'h3C;
        #1 rst_n = 0;
        @(posedge clk); #2; cmp(1'b0); #1;                // first edge in reset
        cyc(0, 0, 0, 8'h00);
        cyc(0, 1, 1, 8'h11);                              // operations during reset are ignored
        cyc(0, 1, 0, 8'h22);

        // ---- directed ----
        // reads on an empty FIFO are refused
        cyc(1, 0, 1, 8'h00); cyc(1, 0, 1, 8'h00); idle;
        // single write / read
        wr(8'hA5); idle; idle; rdn; idle; rdn; idle;
        // write+read at the same time on an empty FIFO: write accepted, read refused
        wrd(8'h5A); idle; rdn; idle;
        // fill completely, then extra writes while full are refused
        for (i = 0; i < 16; i = i + 1) wr(8'h10 + i[7:0]);
        wr(8'hEE); wr(8'hEF); idle;
        // read one and write one while one slot is free: occupancy stays
        rdn; idle; wr(8'hF0); wr(8'hF1);               // second write refused (full again)
        // drain everything, extra reads on empty
        for (i = 0; i < 19; i = i + 1) rdn;
        idle; idle;
        // steady simultaneous read+write at various occupancies, many laps (pointer wrap incl. extra bit)
        for (k = 0; k < 16; k = k + 1) begin
            // bring occupancy to k
            for (i = 0; i < k; i = i + 1) wr($urandom);
            for (i = 0; i < 40; i = i + 1) wrd($urandom);
            for (i = 0; i < k + 2; i = i + 1) rdn;
            idle;
        end
        // fill / drain laps with alternating patterns
        for (lap = 0; lap < 6; lap = lap + 1) begin
            for (i = 0; i < 16 + lap; i = i + 1) wr($urandom);
            for (i = 0; i < 16 + lap; i = i + 1) rdn;
        end
        // alternate full/non-full boundary
        for (i = 0; i < 16; i = i + 1) wr($urandom);
        for (i = 0; i < 30; i = i + 1) begin rdn; wr($urandom); end
        for (i = 0; i < 17; i = i + 1) rdn;
        // all-ones / all-zeros / alternating data
        for (i = 0; i < 16; i = i + 1) wr((i % 3 == 0) ? 8'hFF : (i % 3 == 1) ? 8'h00 : 8'hAA);
        for (i = 0; i < 16; i = i + 1) rdn;
        // reset while full, reset while partially full, then check emptiness and reuse
        for (i = 0; i < 16; i = i + 1) wr($urandom);
        cyc(0, 0, 0, 8'h00); idle; idle;
        for (i = 0; i < 5; i = i + 1) wr($urandom);
        cyc(0, 1, 1, 8'h77); cyc(0, 0, 0, 8'h00); cyc(1, 1, 0, 8'h81);
        rdn; rdn; idle;
        for (i = 0; i < 8; i = i + 1) wr($urandom);
        cyc(0, 0, 1, 8'h00); rdn; wr(8'h42); rdn; idle;

        // ---- random ----
        for (seg = 0; seg < 48; seg = seg + 1) begin
            pw = pwt[seg % 12]; pr = prt[seg % 12];
            for (i = 0; i < 400; i = i + 1) begin
                rv = $urandom;
                if (rv[31:24] < 2) begin                  // occasional reset, 1-3 cycles
                    cyc(0, rv[0], rv[1], rv[15:8]);
                    if (rv[2]) cyc(0, rv[3], rv[4], $urandom);
                    if (rv[5] & rv[6]) cyc(0, rv[7], rv[8], $urandom);
                end else begin
                    cyc(1, ($urandom_range(0, 99) < pw), ($urandom_range(0, 99) < pr), $urandom);
                end
            end
        end

        $display("Hint: coverage: cycles with wfull=%0d, with rempty=%0d", n_full, n_empty);
        #1 $finish;
    end

    final begin
        $display("Hint: errors=%0d samples=%0d", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
