module TopModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    input  wire       valid_a,
    input  wire       ready_b,
    output wire       ready_a,
    output reg        valid_b,
    output reg [9:0]  data_out
);
    reg [1:0] cnt;   // inputs received in the current group of 4

    // ready_a is low only while an output is waiting and downstream is not ready
    assign ready_a = ~(valid_b & ~ready_b);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            data_out <= 10'd0;
            valid_b  <= 1'b0;
        end else begin
            if (valid_b && ready_b)
                valid_b <= 1'b0;                 // output transferred

            if (valid_a && ready_a) begin
                // running sum; the first input of a group restarts it
                data_out <= ((cnt == 2'd0) ? 10'd0 : data_out) + {2'b00, data_in};
                cnt <= cnt + 2'd1;
                if (cnt == 2'd3)
                    valid_b <= 1'b1;             // 4th input: sum is ready
            end
        end
    end
endmodule
