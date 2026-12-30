module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    input  wire       valid_a,
    input  wire       ready_b,
    output wire       ready_a,
    output reg        valid_b,
    output reg  [9:0] data_out
);
    reg [1:0] cnt;                                   // inputs of the current group already received

    // low only while an output word is pending and downstream is not ready
    assign ready_a = ~valid_b | ready_b;
    wire in_hs = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b && ready_b)
                valid_b <= 1'b0;
            if (in_hs) begin
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : (data_out + {2'b00, data_in});
                cnt      <= cnt + 2'd1;
                if (cnt == 2'd3)
                    valid_b <= 1'b1;
            end
        end
    end
endmodule
