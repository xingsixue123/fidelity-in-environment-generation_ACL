// Reference model: accumulate groups of 4 inputs (valid/ready on both sides).
// ready_a = !(valid_b && !ready_b); an input is received at an edge with valid_a && ready_a;
// data_out shows the running sum (the first input of a group restarts it) from the cycle after each input;
// valid_b rises after the 4th input of a group and falls after an edge with ready_b = 1.
// Reset (active low; its synchronous/asynchronous nature is unspecified): data_out = 0, valid_b = 0, count = 0.
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] data_in,
    input            valid_a,
    input            ready_b,
    output           ready_a,
    output reg       valid_b,
    output reg [9:0] data_out
);
    reg [1:0] cnt;
    assign ready_a = !(valid_b && !ready_b);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 2'd0; valid_b <= 1'b0; data_out <= 10'd0;
        end else begin
            if (valid_b && ready_b) valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                data_out <= ((cnt == 2'd0) ? 10'd0 : data_out) + {2'b00, data_in};
                cnt      <= cnt + 2'd1;
                if (cnt == 2'd3) valid_b <= 1'b1;
            end
        end
    end
endmodule
