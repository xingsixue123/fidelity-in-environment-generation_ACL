// Reference: accumulate groups of 4 bytes into a 10-bit sum with valid/ready handshakes on both sides.
//  ready_a = !valid_b | ready_b (low only while valid_b is high and ready_b is low).
//  A byte is received when valid_a && ready_a at a clock edge; data_out (registered) shows the running sum from the
//  following cycle (first byte of a group restarts the sum); valid_b is raised after the 4th byte and stays
//  high until the edge at which ready_b is high.
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] data_in,
    input        valid_a,
    input        ready_b,
    output       ready_a,
    output reg   valid_b,
    output reg [9:0] data_out
);
    reg [1:0] cnt;
    assign ready_a = !valid_b | ready_b;
    wire take = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (take) begin
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : data_out + {2'b00, data_in};
                cnt      <= cnt + 2'd1;
            end
            if (take && cnt == 2'd3) valid_b <= 1'b1;
            else if (valid_b && ready_b) valid_b <= 1'b0;
        end
    end
endmodule
