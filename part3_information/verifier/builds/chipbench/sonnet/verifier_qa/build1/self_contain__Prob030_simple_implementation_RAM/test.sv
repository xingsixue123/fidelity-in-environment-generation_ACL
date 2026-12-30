// Testbench for the 8x4 dual-port RAM with registered read (async active-low reset clears read_data only).
// Addresses are always 0..7. During reset write_en is kept low, and after a mid-run reset every location is
// rewritten before reads resume (memory contents after a reset are not graded).
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    reg        read_en, write_en;
    reg  [7:0] read_addr, write_addr;
    reg  [3:0] write_data;
    wire [3:0] rd_ref, rd_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                     .write_addr(write_addr), .write_data(write_data), .read_data(rd_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                     .write_addr(write_addr), .write_data(write_data), .read_data(rd_dut));

    localparam W = 4;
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
            if (differs(rd_ref, rd_dut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b re=%b we=%b ra=%0d wa=%0d wd=%h read_data ref=%h dut=%h",
                             $time, rst_n, read_en, write_en, read_addr, write_addr, write_data, rd_ref, rd_dut);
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

    task automatic rd(input [2:0] a);   // one registered read of address a (no write)
        begin
            read_en = 1; read_addr = {5'b0, a}; write_en = 0; cyc;
            read_en = 0;
        end
    endtask
    task automatic wr(input [2:0] a, input [3:0] d);
        begin
            write_en = 1; write_addr = {5'b0, a}; write_data = d; read_en = 0; cyc;
            write_en = 0;
        end
    endtask
    task automatic rewrite_all;
        integer q;
        begin
            for (q = 0; q < 8; q = q + 1) wr(q[2:0], $urandom);
        end
    endtask

    integer k, n, run, pr, pw;
    reg [3:0] t;
    initial begin
        rst_n = 1; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        #5 rst_n = 0;
        read_en = 1; read_addr = 8'd3;                // reads while reset is active still give 0
        repeat (3) cyc;
        read_en = 0;
        rst_off;
        cyc;
        // power-up contents: every location reads 0 before it is written; read_data holds when read_en = 0
        for (k = 0; k < 8; k = k + 1) begin rd(k); cyc; end
        for (k = 7; k >= 0; k = k - 1) rd(k);
        // write location by location, read back, read_data holds between reads
        for (k = 0; k < 8; k = k + 1) wr(k, k + 8);
        for (k = 0; k < 8; k = k + 1) begin rd(k); cyc; cyc; end
        for (k = 0; k < 8; k = k + 1) rd(7 - k);
        // reads of unwritten pattern: overwrite and read back, same-cycle read/write on the same address (old data returned)
        for (k = 0; k < 8; k = k + 1) begin
            write_en = 1; write_addr = k; write_data = ~k[3:0]; read_en = 1; read_addr = k; cyc;
            write_en = 0; read_en = 0; cyc;
            rd(k);
        end
        // simultaneous read and write at different addresses
        for (k = 0; k < 8; k = k + 1) begin
            write_en = 1; write_addr = k; write_data = k + 1; read_en = 1; read_addr = (k + 3) % 8; cyc;
        end
        write_en = 0; read_en = 0; cyc;
        // write with read_en low must not touch read_data, read_en high with write_en low repeated
        wr(2, 4'hA); wr(2, 4'h5); rd(2); wr(2, 4'hC); cyc; rd(2); rd(2);
        // write enable low with new data/address must not write
        write_en = 0; write_addr = 5; write_data = 4'hF; read_en = 1; read_addr = 5; cyc; read_en = 0; cyc;
        // asynchronous reset mid-run: clears read_data immediately; memory rewritten afterwards
        for (k = 0; k < 16; k = k + 1) begin
            rewrite_all;
            rd(k % 8); cyc;
            rst_on;
            case (k % 4)
                0: begin #20 rst_n = 1; end                // pulse spanning no clock edge
                1: begin cyc; rst_off; end
                2: begin read_en = 1; read_addr = k % 8; cyc; cyc; read_en = 0; rst_off; end   // read_en during reset
                3: begin cyc; #20 rst_n = 1; end
            endcase
            cyc;
            rewrite_all;                                   // every location rewritten before reads resume
            for (n = 0; n < 8; n = n + 1) rd(($urandom) % 8);
        end
        // random traffic with various densities
        for (run = 0; run < 6; run = run + 1) begin
            pr = (run % 3 == 0) ? 2 : (run % 3 == 1) ? 4 : 8;
            pw = (run % 2 == 0) ? 2 : 3;
            for (k = 0; k < 250; k = k + 1) begin
                read_en    = ($urandom % pr) != 0;
                write_en   = ($urandom % pw) == 0;
                write_addr = $urandom % 8;
                read_addr  = ($urandom % 3 == 0) ? write_addr : ($urandom % 8);
                write_data = $urandom;
                cyc;
                if ($urandom % 90 == 0) begin
                    read_en = 0; write_en = 0;
                    rst_on; repeat ($urandom % 3) cyc; rst_off; cyc;
                    rewrite_all;
                end
            end
        end
        read_en = 0; write_en = 0;
        repeat (5) cyc;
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
