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
    reg [1:0] cnt;      // inputs of the current group already accepted (0..3)

    assign ready_a = ~(valid_b & ~ready_b);
    wire in_acc  = valid_a & ready_a;
    wire out_acc = valid_b & ready_b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (out_acc)
                valid_b <= 1'b0;
            if (in_acc) begin
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : (data_out + {2'b00, data_in});
                cnt      <= cnt + 2'd1;          // wraps 3 -> 0
                if (cnt == 2'd3)
                    valid_b <= 1'b1;
            end
        end
    end
endmodule
