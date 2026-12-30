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
    reg [1:0] cnt;     // inputs already accepted in the current group of four

    // low only while an output is pending and the consumer is not ready
    assign ready_a = ~(valid_b & ~ready_b);

    wire take = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b & ready_b)
                valid_b <= 1'b0;                              // output transferred
            if (take) begin
                // running sum; the first input of a group restarts it
                data_out <= ((cnt == 2'd0) ? 10'd0 : data_out) + {2'b00, data_in};
                cnt      <= cnt + 2'd1;
                if (cnt == 2'd3)
                    valid_b <= 1'b1;                          // the fourth input completes the group
            end
        end
    end
endmodule
