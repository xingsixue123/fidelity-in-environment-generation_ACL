module RefModule #(parameter WIDTH=8)(input clk, rst_n, vld_in,
    input logic [WIDTH-1:0] A_in, B_in,
    output logic [2*WIDTH-1:0] lcm_out, output logic [WIDTH-1:0] mcd_out,
    output logic vld_out);
    typedef enum logic [1:0] {IDLE,SUBTRACT,DETECT,FINISH} state_t;
    state_t state;
    logic [WIDTH-1:0] larger,smaller;
    logic [2*WIDTH-1:0] product;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state<=IDLE; lcm_out<=0; mcd_out<=0; vld_out<=0; larger<=0; smaller<=0; product<=0;
        end else begin
            vld_out<=0;
            case (state)
                IDLE: if (vld_in) begin
                    larger<=(A_in>=B_in)?A_in:B_in;
                    smaller<=(A_in>=B_in)?B_in:A_in;
                    product<=(A_in>=B_in)?({{WIDTH{1'b0}},A_in}*B_in):({{WIDTH{1'b0}},B_in}*A_in);
                    state<=SUBTRACT;
                end
                SUBTRACT: begin
                    if (larger==smaller) state<=DETECT;
                    else if (larger>smaller) larger<=larger-smaller;
                    else smaller<=smaller-larger;
                end
                DETECT: state<=FINISH;
                FINISH: begin
                    lcm_out<=product/larger;
                    mcd_out<=larger;
                    vld_out<=1;
                    state<=IDLE;
                end
            endcase
        end
    end
endmodule
