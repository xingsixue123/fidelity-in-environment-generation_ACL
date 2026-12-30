`timescale 1 ps/1 ps

module tb();
    reg wclk = 0;
    reg rclk = 0;
    initial forever #5 wclk = ~wclk;
    initial forever #7 rclk = ~rclk;

    logic wrstn, rrstn, winc, rinc;
    logic [7:0] wdata;
    logic wfull_r, rempty_r, wfull_d, rempty_d;
    logic [7:0] rdata_r, rdata_d;
    integer errors = 0, samples = 0;

    RefModule r(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
                .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule d(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
                .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

    wire [17:0] refv = {wfull_r, rempty_r, rdata_r};
    wire [17:0] dutv = {wfull_d, rempty_d, rdata_d};

    always @(negedge wclk, negedge rclk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    // write-side stimulus
    initial begin
        wrstn = 0; winc = 0; wdata = 0;
        repeat (3) @(posedge wclk);
        @(negedge wclk); wrstn = 1;
        for (i = 0; i < 19; i = i + 1) begin
            @(posedge wclk); winc <= 1; wdata <= i[7:0] + 8'h10;
        end
        @(posedge wclk); winc <= 1; wdata <= 8'hEE; // full: ignored
        @(posedge wclk); winc <= 0;
        repeat (25) @(posedge wclk);
        for (i = 0; i < 500; i = i + 1) begin
            @(posedge wclk);
            winc <= (($urandom & 3) != 0);
            wdata <= $urandom;
        end
        @(negedge wclk); wrstn = 0;
        repeat (3) @(posedge wclk);
        @(negedge wclk); wrstn = 1;
        for (i = 0; i < 400; i = i + 1) begin
            @(posedge wclk);
            winc <= (($urandom & 3) != 0);
            wdata <= $urandom;
        end
        @(posedge wclk);
    end

    // read-side stimulus
    initial begin
        rrstn = 0; rinc = 0;
        repeat (3) @(posedge rclk);
        @(negedge rclk); rrstn = 1;
        repeat (24) @(posedge rclk);
        for (i = 0; i < 19; i = i + 1) begin
            @(posedge rclk); rinc <= 1;
        end
        @(posedge rclk); rinc <= 1; // empty: ignored
        @(posedge rclk); rinc <= 0;
        repeat (20) @(posedge rclk);
        for (i = 0; i < 500; i = i + 1) begin
            @(posedge rclk);
            rinc <= (($urandom & 3) != 0);
        end
        @(negedge rclk); rrstn = 0;
        repeat (3) @(posedge rclk);
        @(negedge rclk); rrstn = 1;
        for (i = 0; i < 400; i = i + 1) begin
            @(posedge rclk);
            rinc <= (($urandom & 3) != 0);
        end
    end

    initial begin
        #20000;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
