`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: settable hex counter; the internal count (increment, or set_num when set)
// is copied to number one clock later, zero = (copied value == 0) registered with it.
// rst_n asynchronous: count, number and zero 0.
module RefModule (
    input            clk,
    input            rst_n,
    input            set,
    input      [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    reg [3:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 4'd0; number <= 4'd0; zero <= 1'b0;
        end else begin
            cnt    <= set ? set_num : cnt + 4'd1;
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
