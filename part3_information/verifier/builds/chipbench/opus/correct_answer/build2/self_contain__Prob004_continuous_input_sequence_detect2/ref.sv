module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output wire match
);
    // IDLE: nothing, GOT0: "0", GOT01: "01", GOT011: "011", ACC: "0110" seen (accept)
    localparam [2:0] IDLE = 3'd0, GOT0 = 3'd1, GOT01 = 3'd2, GOT011 = 3'd3, ACC = 3'd4;
    reg [2:0] st;
    reg [2:0] nx;

    always @(*) begin
        nx = st;
        if (st == ACC) begin
            // accept cycle: a new detection starts (no overlap); an invalid cycle restarts from scratch
            if (!data_valid) nx = IDLE;
            else             nx = data ? IDLE : GOT0;
        end else if (data_valid) begin
            case (st)
                IDLE:    nx = data ? IDLE   : GOT0;
                GOT0:    nx = data ? GOT01  : GOT0;
                GOT01:   nx = data ? GOT011 : GOT0;
                GOT011:  nx = data ? IDLE   : ACC;
                default: nx = IDLE;
            endcase
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= IDLE;
        else        st <= nx;
    end

    assign match = rst_n & (st == ACC);
endmodule
