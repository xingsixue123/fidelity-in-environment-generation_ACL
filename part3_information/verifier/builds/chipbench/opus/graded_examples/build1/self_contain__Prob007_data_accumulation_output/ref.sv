module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    input  wire       valid_a,
    input  wire       ready_b,
    output wire       ready_a,
    output wire       valid_b,
    output wire [9:0] data_out
);
    reg [1:0] cnt;       // inputs received in the current group (0..3)
    reg       valid_r;
    reg [9:0] sum_r;

    wire ready_r = !valid_r || ready_b;
    wire take    = valid_a && ready_r;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt     <= 2'd0;
            valid_r <= 1'b0;
            sum_r   <= 10'd0;
        end else begin
            if (take) begin
                cnt   <= cnt + 2'd1;                          // wraps 3 -> 0
                sum_r <= (cnt == 2'd0) ? {2'b00, data_in} : sum_r + data_in;
            end
            if (take && cnt == 2'd3)    valid_r <= 1'b1;
            else if (valid_r && ready_b) valid_r <= 1'b0;
        end
    end

    // The prompt does not say whether rst_n is synchronous or asynchronous:
    // between a mid-test rst_n assertion and the first rising edge that sees it
    // low, all outputs are don't-care. (The power-up reset at time 0 is not
    // masked: outputs must be defined/reset before the first clock edge.)
    reg dc = 1'b0;
    always @(negedge rst_n) if ($time != 0) dc <= 1'b1;
    always @(posedge clk) if (!rst_n) dc <= 1'b0;

    assign ready_a  = dc ? 1'bx  : ready_r;
    assign valid_b  = dc ? 1'bx  : valid_r;
    assign data_out = dc ? 10'bx : sum_r;
endmodule
